"""Lifecycle cost model for shared enumeration mappings (lab-defined).

Inspired by the abstract of arXiv:2612.36869 (Wang & Wang).  Only the
abstract was read; every definition below is the lab's own.

Model
-----
There are ``n`` collections.  Each collection is a set of elements drawn
from a shared universe, plus usage counters: how often it is scanned,
enumerated, counted, and how often identifiers are converted between
pairs of collections.  A global first-registration order (a permutation
of the distinct elements) records the order in which elements were first
registered across the whole program.

A *sharing partition* groups collections; each group shares one
enumeration mapping that assigns dense integer identifiers to the union
of its elements, in first-registration order.  A collection stores a
dense array indexed by identifier, so its storage length is
``max identifier of its elements + 1`` -- a small collection that joins a
group where its elements were registered late pays for a long, mostly
empty array.  Lifecycle cost components (all exact ``Fraction``):

- initialization: registering each distinct element of a group once
  (sharing removes duplicate registrations of shared elements);
- relocation: the group mapping grows by doubling; crossing a power of
  two copies the existing entries;
- storage: per slot of each collection's dense array;
- scanning / enumeration: each scan or enumeration walks the whole
  dense array, holes included;
- identifier conversion: converting between collections of the same
  group is free (same identifiers); across groups it costs a lookup
  per converted element;
- count queries: counting a collection costs a scan, unless the
  execution optimizer's count simplification applies (see below).

The execution optimizer rewrites an operation trace: repeated
scan/count/convert operations with no intervening mutation of the
involved collections are redundant and eliminated; a count of a
collection whose element set equals its whole group union is answered
from the mapping size.  Because count simplification depends on the
partition, it changes partition costs -- the two stages interact.

Selective evaluation: a cheap lower bound per partition (charging
init, relocation and conversion exactly, but charging each collection only its own
distinct-element count for storage/scan/enumeration) guides exact
evaluation in bound order until the bound reaches the best exact cost
found, preserving the exhaustive optimum.
"""

from fractions import Fraction
from itertools import combinations


# ---------------------------------------------------------------- model

class Weights:
    """Per-unit lifecycle cost weights (exact Fractions)."""

    def __init__(self, init=Fraction(4), relocate=Fraction(1),
                 storage=Fraction(1), scan=Fraction(1),
                 enumerate_=Fraction(1), convert=Fraction(2),
                 count=Fraction(1)):
        self.init = Fraction(init)
        self.relocate = Fraction(relocate)
        self.storage = Fraction(storage)
        self.scan = Fraction(scan)
        self.enumerate = Fraction(enumerate_)
        self.convert = Fraction(convert)
        self.count = Fraction(count)


class Instance:
    """Collections, registration order and usage counters.

    ``collections``: list of frozensets of hashable elements.
    ``order``: permutation of the union of all elements (first
    registration order).  ``scans``/``enums``/``counts``: per-collection
    operation counts.  ``conversions``: dict (i, j) -> number of element
    identifiers converted from collection i to collection j.
    """

    def __init__(self, collections, order, scans=None, enums=None,
                 counts=None, conversions=None):
        self.collections = [frozenset(c) for c in collections]
        self.n = len(self.collections)
        union = frozenset().union(*self.collections) if self.collections \
            else frozenset()
        if frozenset(order) != union or len(order) != len(union):
            raise ValueError("order must permute the union of elements")
        self.order = list(order)
        self.rank = {e: i for i, e in enumerate(self.order)}
        self.scans = list(scans) if scans is not None else [0] * self.n
        self.enums = list(enums) if enums is not None else [0] * self.n
        self.counts = list(counts) if counts is not None else [0] * self.n
        self.conversions = dict(conversions or {})
        self._group_cache = {}


def group_ids(instance, group):
    """Identifier assignment of one sharing group: union elements in
    first-registration order get dense ids 0..m-1."""
    elems = sorted(frozenset().union(
        *[instance.collections[i] for i in group]),
        key=lambda e: instance.rank[e])
    return {e: k for k, e in enumerate(elems)}


def array_length(instance, ids, i):
    """Dense-array length of collection i under its group's mapping."""
    if not instance.collections[i]:
        return 0
    return max(ids[e] for e in instance.collections[i]) + 1


def relocation_copies(m):
    """Entries copied while a mapping grows from capacity 1 by doubling
    to hold m entries: copies happen at sizes 1, 2, 4, ... < m."""
    total, cap = 0, 1
    while cap < m:
        total += cap
        cap *= 2
    return total


def _group_cost(instance, group, w, count_simplification):
    """Cached (components, group index set) for one sharing group."""
    key = (group, count_simplification,
           w.init, w.relocate, w.storage, w.scan, w.enumerate, w.count)
    hit = instance._group_cache.get(key)
    if hit is not None:
        return hit
    ids = group_ids(instance, group)
    m = len(ids)
    comp = {k: Fraction(0) for k in
            ("init", "relocate", "storage", "scan", "enumerate",
             "convert", "count")}
    comp["init"] += w.init * m
    comp["relocate"] += w.relocate * relocation_copies(m)
    for i in group:
        length = array_length(instance, ids, i)
        comp["storage"] += w.storage * length
        comp["scan"] += w.scan * instance.scans[i] * length
        comp["enumerate"] += w.enumerate * instance.enums[i] * length
        if not (count_simplification and
                instance.collections[i] == frozenset(ids)):
            comp["count"] += w.count * instance.counts[i] * length
    instance._group_cache[key] = comp
    return comp


def partition_cost(instance, partition, w, count_simplification=False):
    """Exact lifecycle cost of a sharing partition.

    ``partition`` is a tuple of tuples of collection indices.
    Returns (total, components dict)."""
    comp = {k: Fraction(0) for k in
            ("init", "relocate", "storage", "scan", "enumerate",
             "convert", "count")}
    group_of = {}
    for g, group in enumerate(partition):
        group = tuple(sorted(group))
        gc = _group_cost(instance, group, w, count_simplification)
        for k in comp:
            comp[k] += gc[k]
        for i in group:
            group_of[i] = g
    for (i, j), k in instance.conversions.items():
        if group_of[i] != group_of[j]:
            comp["convert"] += w.convert * k
    return sum(comp.values()), comp


def lower_bound(instance, partition, w):
    """Admissible lower bound: initialization, relocation and conversion
    are charged exactly (they depend only on the grouping), while each
    collection's array terms are charged at its own distinct-element
    count -- its dense array can never be shorter, whatever the
    registration order inside the group."""
    total = Fraction(0)
    group_of = {}
    for g, group in enumerate(partition):
        union = frozenset().union(
            *[instance.collections[i] for i in group])
        total += w.init * len(union)
        total += w.relocate * relocation_copies(len(union))
        last = max(union, key=lambda e: instance.rank[e]) if union else None
        for i in group:
            group_of[i] = g
            own = len(instance.collections[i])
            # the collection holding the group's last-registered element
            # has array length exactly |union|; others only own-count floor
            floor = len(union) if last in instance.collections[i] else own
            total += (w.storage + w.scan * instance.scans[i]
                      + w.enumerate * instance.enums[i]
                      + w.count * instance.counts[i]) * floor
    for (i, j), k in instance.conversions.items():
        if group_of[i] != group_of[j]:
            total += w.convert * k
    return total


# ------------------------------------------------------------- partitions

def all_partitions(n):
    """All set partitions of range(n) as tuples of tuples, generated
    via restricted-growth strings."""
    if n == 0:
        yield ()
        return
    assign = [0] * n

    def rec(i, ngroups):
        if i == n:
            groups = [[] for _ in range(ngroups)]
            for idx, g in enumerate(assign):
                groups[g].append(idx)
            yield tuple(tuple(g) for g in groups)
            return
        for g in range(ngroups + 1):
            assign[i] = g
            yield from rec(i + 1, max(ngroups, g + 1))

    assign[0] = 0
    yield from rec(1, 1)


def canonical(partition):
    return tuple(sorted(tuple(sorted(g)) for g in partition))


def exhaustive_optimum(instance, w, count_simplification=False):
    """Oracle: evaluate every partition exactly."""
    best, best_parts, evaluated = None, [], 0
    for part in all_partitions(instance.n):
        cost, _ = partition_cost(instance, part, w, count_simplification)
        evaluated += 1
        if best is None or cost < best:
            best, best_parts = cost, [canonical(part)]
        elif cost == best:
            best_parts.append(canonical(part))
    return best, best_parts, evaluated


def selective_optimum(instance, w, count_simplification=False):
    """Evaluate partitions exactly in lower-bound order until the bound
    reaches the incumbent; returns (best, best_partitions, n_exact,
    n_partitions).  The bound must stay admissible under count
    simplification, so when it is on the count term is dropped from
    the bound as well."""
    parts = list(all_partitions(instance.n))
    if count_simplification:
        w_lb = Weights(w.init, w.relocate, w.storage, w.scan,
                       w.enumerate, w.convert, Fraction(0))
        # count term zeroed in bound only; scans etc. still charged
        bounds = []
        for part in parts:
            inst_lb = Instance(instance.collections, instance.order,
                               instance.scans, instance.enums,
                               [0] * instance.n, instance.conversions)
            bounds.append(lower_bound(inst_lb, part, w))
    else:
        bounds = [lower_bound(instance, part, w) for part in parts]
    order_idx = sorted(range(len(parts)), key=lambda k: bounds[k])
    best, best_parts, n_exact = None, [], 0
    for k in order_idx:
        if best is not None and bounds[k] > best:
            break
        cost, _ = partition_cost(instance, parts[k], w,
                                 count_simplification)
        n_exact += 1
        if best is None or cost < best:
            best, best_parts = cost, [canonical(parts[k])]
        elif cost == best:
            best_parts.append(canonical(parts[k]))
    return best, best_parts, n_exact, len(parts)


def all_shared(n):
    return (tuple(range(n)),)


def all_separate(n):
    return tuple((i,) for i in range(n))


def greedy_merge(instance, w, count_simplification=False):
    """Agglomerative: repeatedly merge the pair of groups with the
    largest cost decrease; stop when no merge helps."""
    part = [tuple([i]) for i in range(instance.n)]
    cur, _ = partition_cost(instance, tuple(part), w, count_simplification)
    while len(part) > 1:
        best_gain, best_part, best_cost = Fraction(0), None, None
        for a, b in combinations(range(len(part)), 2):
            cand = [part[k] for k in range(len(part)) if k not in (a, b)]
            cand.append(tuple(sorted(part[a] + part[b])))
            cost, _ = partition_cost(instance, tuple(cand), w,
                                     count_simplification)
            if cur - cost > best_gain:
                best_gain, best_part, best_cost = cur - cost, cand, cost
        if best_part is None:
            break
        part, cur = best_part, best_cost
    return canonical(tuple(part)), cur


def greedy_split(instance, w, count_simplification=False):
    """Divisive: start all-shared, repeatedly extract the single
    collection whose removal into its own group helps most."""
    part = [tuple(range(instance.n))]
    cur, _ = partition_cost(instance, tuple(part), w, count_simplification)
    while True:
        best_gain, best_part, best_cost = Fraction(0), None, None
        for gi, group in enumerate(part):
            if len(group) < 2:
                continue
            for i in group:
                cand = [part[k] for k in range(len(part)) if k != gi]
                cand.append(tuple(x for x in group if x != i))
                cand.append((i,))
                cost, _ = partition_cost(instance, tuple(cand), w,
                                         count_simplification)
                if cur - cost > best_gain:
                    best_gain, best_part, best_cost = cur - cost, cand, cost
        if best_part is None:
            break
        part, cur = best_part, best_cost
    return canonical(tuple(part)), cur


def local_search(instance, w, start, count_simplification=False):
    """Move-one-collection local search (including to a fresh group)."""
    part = [tuple(g) for g in start]
    cur, _ = partition_cost(instance, tuple(part), w, count_simplification)
    improved = True
    while improved:
        improved = False
        for gi in range(len(part)):
            for i in list(part[gi]):
                targets = [k for k in range(len(part)) if k != gi]
                targets.append(None)  # fresh singleton group
                for t in targets:
                    cand = []
                    for k, group in enumerate(part):
                        if k == gi:
                            rest = tuple(x for x in group if x != i)
                            if rest:
                                cand.append(rest)
                        elif k == t:
                            cand.append(tuple(sorted(group + (i,))))
                        else:
                            cand.append(group)
                    if t is None:
                        cand.append((i,))
                    cand_t = canonical(tuple(cand))
                    if cand_t == canonical(tuple(part)):
                        continue
                    cost, _ = partition_cost(instance, cand_t, w,
                                             count_simplification)
                    if cost < cur:
                        part, cur, improved = list(cand_t), cost, True
                        break
                if improved:
                    break
            if improved:
                break
    return canonical(tuple(part)), cur


# ------------------------------------------------- execution trace model

def run_trace(instance, partition, w, trace, optimize=False):
    """Execute an operation trace and return (results, total_cost).

    Operations: ("scan", i), ("count", i), ("enumerate", i),
    ("convert", i, j, k) convert k identifiers i->j,
    ("mutate", i) invalidates cached results involving i.
    With ``optimize=True`` the execution optimizer eliminates redundant
    scan/count/enumerate/convert operations whose inputs have not
    mutated since the same operation last ran, and answers counts of a
    collection equal to its group union from the mapping size.
    Results are identical either way (checked by tests)."""
    group_of, ids_of, length = {}, {}, {}
    for g, group in enumerate(partition):
        ids = group_ids(instance, group)
        for i in group:
            group_of[i] = g
            ids_of[i] = ids
            length[i] = array_length(instance, ids, i)
    version = [0] * instance.n
    cache = {}
    results, cost = [], Fraction(0)
    for op in trace:
        kind = op[0]
        if kind == "mutate":
            version[op[1]] += 1
            results.append(None)
            continue
        if kind in ("scan", "count", "enumerate"):
            i = op[1]
            result = (len(instance.collections[i]) if kind == "count"
                      else tuple(sorted(instance.collections[i],
                                        key=lambda e: ids_of[i][e])))
            key = (kind, i, version[i])
            if optimize and key in cache:
                results.append(result)
                continue
            if optimize and kind == "count" and \
                    instance.collections[i] == frozenset(ids_of[i]):
                cache[key] = True
                results.append(result)
                continue
            weight = {"scan": w.scan, "count": w.count,
                      "enumerate": w.enumerate}[kind]
            cost += weight * length[i]
            cache[key] = True
            results.append(result)
        elif kind == "convert":
            _, i, j, k = op
            key = ("convert", i, j, k, version[i], version[j])
            if optimize and key in cache:
                results.append(k)
                continue
            if group_of[i] != group_of[j]:
                cost += w.convert * k
            cache[key] = True
            results.append(k)
        else:
            raise ValueError(f"unknown op {kind!r}")
    return results, cost
