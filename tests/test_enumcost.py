import random
import unittest
from fractions import Fraction

from enumcost.core import (
    Instance, Weights, all_partitions, all_separate, all_shared,
    array_length, canonical, exhaustive_optimum, greedy_merge,
    greedy_split, group_ids, local_search, lower_bound, partition_cost,
    relocation_copies, run_trace, selective_optimum,
)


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


class TestPartitions(unittest.TestCase):
    def test_bell_numbers(self):
        self.assertEqual([len(list(all_partitions(n)))
                          for n in range(1, 8)],
                         [1, 2, 5, 15, 52, 203, 877])

    def test_partitions_cover(self):
        for part in all_partitions(5):
            flat = sorted(i for g in part for i in g)
            self.assertEqual(flat, list(range(5)))


class TestModel(unittest.TestCase):
    def test_relocation_copies(self):
        self.assertEqual([relocation_copies(m) for m in
                          (0, 1, 2, 3, 4, 5, 8, 9, 200)],
                         [0, 0, 1, 3, 3, 7, 7, 15, 255])

    def test_group_ids_follow_registration_order(self):
        inst = Instance([frozenset({10, 20}), frozenset({20, 30})],
                        [30, 20, 10])
        self.assertEqual(group_ids(inst, (0, 1)), {30: 0, 20: 1, 10: 2})
        self.assertEqual(group_ids(inst, (0,)), {20: 0, 10: 1})

    def test_array_length_inflation(self):
        big = frozenset(range(200))
        inst = Instance([big, frozenset({199})], list(range(200)))
        ids = group_ids(inst, (0, 1))
        self.assertEqual(array_length(inst, ids, 1), 200)
        ids_alone = group_ids(inst, (1,))
        self.assertEqual(array_length(inst, ids_alone, 1), 1)

    def test_early_registration_avoids_inflation(self):
        big = frozenset(range(200))
        inst = Instance([big, frozenset({0})], list(range(200)))
        ids = group_ids(inst, (0, 1))
        self.assertEqual(array_length(inst, ids, 1), 1)

    def test_order_must_permute_union(self):
        with self.assertRaises(ValueError):
            Instance([frozenset({1, 2})], [1, 1])

    def test_empty_collection(self):
        inst = Instance([frozenset(), frozenset({1})], [1], scans=[5, 0])
        cost, comp = partition_cost(inst, ((0, 1),), Weights())
        self.assertEqual(comp["scan"], 0)

    def test_sharing_deduplicates_init(self):
        inst = Instance([frozenset(range(50)), frozenset(range(50))],
                        list(range(50)))
        w = Weights()
        _, shared = partition_cost(inst, ((0, 1),), w)
        _, separate = partition_cost(inst, ((0,), (1,)), w)
        self.assertEqual(shared["init"] * 2, separate["init"])

    def test_conversion_free_within_group(self):
        inst = Instance([frozenset({1}), frozenset({2})], [1, 2],
                        conversions={(0, 1): 10, (1, 0): 5})
        w = Weights()
        _, shared = partition_cost(inst, ((0, 1),), w)
        _, separate = partition_cost(inst, ((0,), (1,)), w)
        self.assertEqual(shared["convert"], 0)
        self.assertEqual(separate["convert"], w.convert * 15)

    def test_hand_computed_cost(self):
        # one collection {a,b}, registered a then b; scans=2
        inst = Instance([frozenset({"a", "b"})], ["a", "b"], scans=[2])
        w = Weights(init=Fraction(4), relocate=Fraction(1),
                    storage=Fraction(1), scan=Fraction(1))
        total, comp = partition_cost(inst, ((0,),), w)
        # init 8, relocate 1 (cap 1->2), storage 2, scan 2*2=4
        self.assertEqual(total, Fraction(15))
        self.assertEqual(comp["relocate"], Fraction(1))


class TestOptimization(unittest.TestCase):
    def test_lower_bound_admissible(self):
        rng = random.Random(1)
        w = Weights()
        for _ in range(15):
            inst = rand_instance(rng, 6, 30, 0.35, 6, 40)
            for part in all_partitions(6):
                self.assertLessEqual(
                    lower_bound(inst, part, w),
                    partition_cost(inst, part, w)[0])

    def test_selective_matches_exhaustive(self):
        rng = random.Random(2)
        w = Weights()
        for _ in range(15):
            inst = rand_instance(rng, 7, 40, 0.35, 6, 30)
            best, parts, _ = exhaustive_optimum(inst, w)
            sbest, sparts, n_exact, n_all = selective_optimum(inst, w)
            self.assertEqual(sbest, best)
            self.assertTrue(set(sparts) <= set(parts))
            self.assertLessEqual(n_exact, n_all)

    def test_selective_matches_exhaustive_count_simplification(self):
        rng = random.Random(3)
        w = Weights()
        for _ in range(10):
            inst = rand_instance(rng, 6, 30, 0.4, 2, 40)
            inst.counts = [rng.randint(5, 20) for _ in range(6)]
            best, _, _ = exhaustive_optimum(inst, w, True)
            sbest, _, _, _ = selective_optimum(inst, w, True)
            self.assertEqual(sbest, best)

    def test_heuristics_never_beat_optimum(self):
        rng = random.Random(4)
        w = Weights()
        for _ in range(15):
            inst = rand_instance(rng, 7, 40, 0.35, 3, 80)
            best, _, _ = exhaustive_optimum(inst, w)
            self.assertGreaterEqual(greedy_merge(inst, w)[1], best)
            self.assertGreaterEqual(greedy_split(inst, w)[1], best)
            self.assertGreaterEqual(
                local_search(inst, w, all_shared(7))[1], best)
            self.assertGreaterEqual(
                local_search(inst, w, all_separate(7))[1], best)

    def test_count_simplification_free_when_collection_is_union(self):
        inst = Instance([frozenset({1, 2}), frozenset({2})], [1, 2],
                        counts=[10, 0])
        w = Weights()
        _, plain = partition_cost(inst, ((0, 1),), w, False)
        _, simp = partition_cost(inst, ((0, 1),), w, True)
        self.assertEqual(plain["count"], w.count * 10 * 2)
        self.assertEqual(simp["count"], 0)
        # separate: collection 0 is its own union, also free
        _, simp_sep = partition_cost(inst, ((0,), (1,)), w, True)
        self.assertEqual(simp_sep["count"], 0)

    def test_small_late_collection_prefers_separate(self):
        big = frozenset(range(200))
        inst = Instance([big, frozenset({199})], list(range(200)),
                        scans=[0, 10])
        best, parts, _ = exhaustive_optimum(inst, Weights())
        self.assertEqual(parts, [((0,), (1,))])

    def test_small_early_collection_prefers_shared(self):
        big = frozenset(range(200))
        inst = Instance([big, frozenset({0})], list(range(200)),
                        scans=[0, 10])
        best, parts, _ = exhaustive_optimum(inst, Weights())
        self.assertEqual(parts, [((0, 1),)])


class TestTraceOptimizer(unittest.TestCase):
    def setUp(self):
        self.inst = Instance(
            [frozenset({1, 2, 3}), frozenset({3, 4})], [1, 2, 3, 4])
        self.w = Weights()
        self.part = ((0, 1),)

    def test_results_identical_and_cost_not_higher(self):
        trace = [("scan", 0), ("scan", 0), ("count", 1), ("count", 1),
                 ("convert", 0, 1, 5), ("convert", 0, 1, 5),
                 ("enumerate", 1), ("enumerate", 1)]
        r_plain, c_plain = run_trace(self.inst, self.part, self.w, trace)
        r_opt, c_opt = run_trace(self.inst, self.part, self.w, trace,
                                 optimize=True)
        self.assertEqual(r_plain, r_opt)
        self.assertLess(c_opt, c_plain)

    def test_mutation_invalidates_cache(self):
        trace = [("scan", 0), ("mutate", 0), ("scan", 0)]
        _, c_opt = run_trace(self.inst, self.part, self.w, trace,
                             optimize=True)
        _, c_plain = run_trace(self.inst, self.part, self.w, trace)
        self.assertEqual(c_opt, c_plain)

    def test_count_simplification_in_trace(self):
        # collection 0 == group union when separate
        trace = [("count", 0)]
        _, c_opt = run_trace(self.inst, ((0,), (1,)), self.w, trace,
                             optimize=True)
        self.assertEqual(c_opt, 0)
        # shared with collection 1: union is larger, count costs a walk
        _, c_shared = run_trace(self.inst, self.part, self.w, trace,
                                optimize=True)
        self.assertEqual(c_shared, self.w.count * 3)

    def test_unknown_op_rejected(self):
        with self.assertRaises(ValueError):
            run_trace(self.inst, self.part, self.w, [("bogus", 0)])


if __name__ == "__main__":
    unittest.main()
