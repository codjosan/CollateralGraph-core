from dataclasses import replace
from fractions import Fraction as Q
from random import Random
from unittest import TestCase

from collateralgraph.clearing import clear
from collateralgraph.linear import solve_system
from checks.support import valued, fractions
from tests.common import fixture


class LinearMilestone(TestCase):
    def test_pivot_swap(self):
        rows = fractions((0, 2), (3, 4))
        solution = solve_system(rows, (Q(6), Q(15)))
        self.assertEqual(solution.particular, (1, 3))
        self.assertEqual(solution.kernel, ())
        self.assertEqual(solution.pivots, (0,1))

    def test_two_free_dimensions(self):
        solution = solve_system(fractions((1,1,2),(2,2,4),(3,3,6)), (Q(1),Q(2),Q(3)))
        self.assertEqual(solution.particular, (1,0,0))
        self.assertEqual(solution.pivots, (0,))
        self.assertEqual(solution.kernel, ((-1,1,0),(-2,0,1)))

    def test_inconsistent_linear_system(self):
        with self.assertRaises(ValueError):
            solve_system(fractions((1,-1),(-1,1)), (Q(1),Q(0)))


class ClearingMilestone(TestCase):
    def test_mutual(self):
        _, _, proof = valued("mutual")
        expected = {"A": Q(96,7), "B": Q(52,7)}
        self.assertEqual(proof.least, expected)
        self.assertEqual(proof.greatest, expected)

    def test_singular_closed(self):
        _, _, proof = valued("closed")
        self.assertEqual(proof.least, {"A": 0, "B": 0, "C": 7})
        self.assertEqual(proof.greatest, {"A": None, "B": None, "C": 7})
        family, = [c for c in proof.components if c["kind"] == "linear_family"]
        self.assertEqual(tuple(family["members"]), ("A", "B"))
        self.assertEqual([[Q(x) for x in row] for row in family["kernel"]], [[1,1]])

    def test_inconsistent_book_rejected(self):
        b = fixture("inconsistent")
        with self.assertRaises(ValueError):
            clear(b, b.base())

    def test_bounded_interval(self):
        _, _, proof = valued("bounded")
        self.assertEqual(proof.least, {"A": 0})
        self.assertEqual(proof.greatest, {"A": 10})

    def test_mixed_bounds(self):
        _, _, proof = valued("mixed_bounds")
        self.assertEqual(proof.least, {"A": 0, "B": 0})
        self.assertEqual(proof.greatest, {"A": 10, "B": 5})

    def test_asymptotic_is_exact(self):
        _, _, proof = valued("asymptotic")
        self.assertEqual(proof.least, {"A": 2})
        self.assertEqual(proof.greatest, {"A": 2})

    def test_nearly_singular_is_unique(self):
        _, _, proof = valued("near_closed")
        self.assertEqual(proof.least, {"A": 10**6})
        self.assertEqual(proof.greatest, proof.least)

    def test_bad_supersolution(self):
        b = fixture("asymptotic")
        b = replace(b, vaults=(replace(b.vaults[0], ceiling=Q(1)),))
        with self.assertRaises(ValueError):
            clear(b, b.base())

    def test_priority_switch(self):
        b, state, before = valued("priority")
        _, _, after = valued("priority", replace(state, events=("default",)))
        self.assertEqual(before.least, {"Issuer": 8, "Fund": 3})
        self.assertEqual(after.least, {"Issuer": 8, "Fund": Q(3,2)})

    def test_input_order(self):
        for name in ("priority","mutual","closed","bounded","mixed_bounds"):
            b, state, proof = valued(name)
            for seed in (0, 1, 44):
                rng = Random(seed)
                def shuffle(seq):
                    return tuple(rng.sample(seq, len(seq)))
                other = replace(b, primitives=shuffle(b.primitives), vaults=shuffle(b.vaults),
                                stakes=shuffle(b.stakes), assets=shuffle(b.assets))
                candidate = clear(other, replace(state, prices=shuffle(state.prices)))
                self.assertEqual((candidate.least, candidate.greatest), (proof.least, proof.greatest))
