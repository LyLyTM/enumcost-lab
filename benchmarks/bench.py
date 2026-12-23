"""Benchmarks for enumcost-lab.  Fixed seeds; exact Fraction costs.

Run: python3 -m benchmarks.bench
"""

import random
from fractions import Fraction

from enumcost.core import (
    Instance, Weights, all_separate, all_shared, exhaustive_optimum,
    greedy_merge, greedy_split, local_search, partition_cost,
    relocation_copies, run_trace, selective_optimum,
)

W = Weights()


def rand_instance(rng, n, universe, p, scans, conv):
    colls = [frozenset(e for e in range(universe) if rng.random() < p)
             for _ in range(n)]
    union = sorted(set().union(*colls))
    rng.shuffle(union)
    conversions = {(i, j): rng.randint(0, conv)
                   for i in range(n) for j in range(n)
                   if i != j and rng.random() < 0.5}
    return Instance(colls, union,
                    scans=[rng.randint(0, scans) for _ in range(n)],
                    enums=[rng.randint(0, scans) for _ in range(n)],
                    counts=[rng.randint(0, scans) for _ in range(n)],
                    conversions=conversions)


def table1_inflation():
    print("## 1. Small collection joining a big group: registration "
          "position decides")
    print("big collection = 200 elements; small = 1 element at "
          "registration position pos; small scanned s times")
    print("| pos | scans | shared | separate | winner |")
    print("|---|---|---|---|---|")
    big = frozenset(range(200))
    for pos in (0, 1, 10, 50, 100, 199):
        for scans in (0, 1, 10):
            inst = Instance([big, frozenset({pos})], list(range(200)),
                            scans=[0, scans])
            shared, _ = partition_cost(inst, ((0, 1),), W)
            separate, _ = partition_cost(inst, ((0,), (1,)), W)
            winner = "shared" if shared < separate else "separate"
            print(f"| {pos} | {scans} | {shared} | {separate} | {winner} |")
    print()


def census_regimes():
    print("## 2-4. Partition census n=7 (877 partitions), 40 instances "
          "per regime")
    print("| regime | opt=shared | opt=separate | opt=interior | "
          "all-shared/opt | all-separate/opt | merge fail | split fail | "
          "local fail | selective exact evals |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for label, scans, conv in (("scan-heavy", 6, 30),
                               ("balanced", 3, 80),
                               ("conversion-heavy", 1, 200)):
        rng = random.Random(42)
        sh = sep = inter = gm = gs = lc = 0
        ratio_sh, ratio_sep, sel = [], [], []
        for _ in range(40):
            inst = rand_instance(rng, 7, 40, 0.35, scans, conv)
            best, parts, _ = exhaustive_optimum(inst, W)
            if any(len(p) == 1 for p in parts):
                sh += 1
            elif any(len(p) == 7 for p in parts):
                sep += 1
            else:
                inter += 1
            ratio_sh.append(float(partition_cost(
                inst, all_shared(7), W)[0] / best))
            ratio_sep.append(float(partition_cost(
                inst, all_separate(7), W)[0] / best))
            if greedy_merge(inst, W)[1] > best:
                gm += 1
            if greedy_split(inst, W)[1] > best:
                gs += 1
            if min(local_search(inst, W, all_shared(7))[1],
                   local_search(inst, W, all_separate(7))[1]) > best:
                lc += 1
            sbest, _, n_exact, _ = selective_optimum(inst, W)
            assert sbest == best
            sel.append(n_exact)
        print(f"| {label} | {sh} | {sep} | {inter} | "
              f"{sum(ratio_sh)/len(ratio_sh):.3f} | "
              f"{sum(ratio_sep)/len(ratio_sep):.3f} | {gm} | {gs} | {lc} | "
              f"{sum(sel)/len(sel):.1f} / 877 |")
    print()


def table5_order():
    print("## 5. Same collections, only registration order shuffled "
          "(n=7, balanced, 30 orders of one instance)")
    rng = random.Random(9)
    base = rand_instance(rng, 7, 40, 0.35, 3, 80)
    costs, opt_parts = [], set()
    for _ in range(30):
        order = list(base.order)
        rng.shuffle(order)
        inst = Instance(base.collections, order, base.scans, base.enums,
                        base.counts, base.conversions)
        best, parts, _ = exhaustive_optimum(inst, W)
        costs.append(best)
        opt_parts.add(parts[0])
    print(f"optimal cost min {min(costs)} max {max(costs)} "
          f"ratio {float(max(costs)/min(costs)):.3f}; "
          f"distinct optimal partitions {len(opt_parts)} / 30 orders")
    print()


def table6_growth_overlap():
    print("## 6. Relocation copies vs mapping size; init dedup vs overlap")
    print("| mapping size m | relocation copies | copies/m |")
    print("|---|---|---|")
    for m in (10, 100, 1000, 10000):
        c = relocation_copies(m)
        print(f"| {m} | {c} | {c/m:.3f} |")
    print()
    print("two collections of 100 elements each, overlap k, no scans/"
          "conversions: shared vs separate total")
    print("| overlap k | shared | separate | winner |")
    print("|---|---|---|---|")
    for k in (0, 10, 50, 90, 100):
        a = frozenset(range(100))
        b = frozenset(range(100 - k, 200 - k))
        order = sorted(a | b)
        inst = Instance([a, b], order)
        shared, _ = partition_cost(inst, ((0, 1),), W)
        separate, _ = partition_cost(inst, ((0,), (1,)), W)
        winner = "shared" if shared < separate else "separate"
        print(f"| {k} | {shared} | {separate} | {winner} |")
    print()


def table7_count_simplification():
    print("## 7. Count simplification changes the optimal partition "
          "(n=6, count-heavy, 30 instances)")
    rng = random.Random(7)
    flips = 0
    saving = []
    for _ in range(30):
        inst = rand_instance(rng, 6, 30, 0.4, 2, 40)
        inst.counts = [rng.randint(5, 20) for _ in range(6)]
        b1, p1, _ = exhaustive_optimum(inst, W, False)
        b2, p2, _ = exhaustive_optimum(inst, W, True)
        if set(p1) != set(p2):
            flips += 1
        saving.append(float((b1 - b2) / b1))
    print(f"optimal partition flips in {flips} / 30 instances; "
          f"mean optimal-cost saving {sum(saving)/len(saving):.3f}")
    print()


def table8_trace_optimizer():
    print("## 8. Execution optimizer on traces (redundancy elimination)")
    rng = random.Random(11)
    for label, mutate_every in (("no mutations", None),
                                ("mutate every 10 ops", 10),
                                ("mutate every 3 ops", 3)):
        inst = rand_instance(rng, 5, 30, 0.4, 0, 0)
        best, parts, _ = exhaustive_optimum(inst, W)
        part = parts[0]
        trace = []
        for step in range(120):
            kind = rng.choice(["scan", "count", "enumerate"])
            trace.append((kind, rng.randrange(5)))
            if rng.random() < 0.3:
                trace.append(("convert", rng.randrange(5),
                              rng.randrange(5), rng.randint(1, 20)))
            if mutate_every and step % mutate_every == mutate_every - 1:
                trace.append(("mutate", rng.randrange(5)))
        r_plain, c_plain = run_trace(inst, part, W, trace)
        r_opt, c_opt = run_trace(inst, part, W, trace, optimize=True)
        assert r_plain == r_opt
        print(f"{label}: plain {c_plain} optimized {c_opt} "
              f"ratio {float(c_opt / c_plain):.3f}")
    print()


def table9_overlap_sweep():
    print("## 9. Overlap sweep: optimal group count (n=7, balanced, "
          "20 instances per p)")
    print("| p(element in collection) | mean optimal groups | "
          "mean collection size |")
    print("|---|---|---|")
    for p in (0.05, 0.15, 0.35, 0.6, 0.9):
        rng = random.Random(13)
        groups, sizes = [], []
        for _ in range(20):
            inst = rand_instance(rng, 7, 40, p, 3, 80)
            best, parts, _ = exhaustive_optimum(inst, W)
            groups.append(len(parts[0]))
            sizes.append(sum(len(c) for c in inst.collections) / 7)
        print(f"| {p} | {sum(groups)/len(groups):.2f} | "
              f"{sum(sizes)/len(sizes):.1f} |")
    print()


if __name__ == "__main__":
    table1_inflation()
    census_regimes()
    table5_order()
    table6_growth_overlap()
    table7_count_simplification()
    table8_trace_optimizer()
    table9_overlap_sweep()
