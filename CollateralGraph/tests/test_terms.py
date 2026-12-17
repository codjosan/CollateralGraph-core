from fractions import Fraction as Q
from unittest import TestCase

from collateralgraph.schema import State
from collateralgraph.terms import apply_terms, external_resources, outside_shares, proceeds, waterfall
from tests.common import fixture


class ContractTests(TestCase):
    def test_mutual_fixed_point(self):
        book = fixture("mutual")
        amounts = {"A": Q(96, 7), "B": Q(52, 7)}
        self.assertEqual(apply_terms(book, book.base(), amounts), amounts)

    def test_closed_ray(self):
        book = fixture("closed")
        for value in (Q(0), Q(7, 11), Q(10**30)):
            x = {"A": value, "B": value, "C": Q(7)}
            self.assertEqual(apply_terms(book, book.base(), x), x)

    def test_inconsistent_closed_cycle(self):
        book = fixture("inconsistent")
        state = book.base()
        current = {"A": Q(0), "B": Q(0)}
        for n in range(1, 5):
            current = apply_terms(book, state, current)
            self.assertEqual(sum(current.values()), n)

    def test_multiple_bounded_solutions(self):
        book = fixture("bounded")
        for x in (Q(0), Q(8, 3), Q(10)):
            self.assertEqual(apply_terms(book, book.base(), {"A": x}), {"A": x})

    def test_mixed_bounds(self):
        book = fixture("mixed_bounds")
        for s in (Q(0), Q(3, 7), Q(5)):
            values = {"A": 2 * s, "B": s}
            self.assertEqual(apply_terms(book, book.base(), values), values)

    def test_approaches_from_below(self):
        book = fixture("asymptotic")
        current = {"A": Q(0)}
        for step in range(1, 21):
            current = apply_terms(book, book.base(), current)
            self.assertEqual(current["A"], 2 - Q(1, 2**(step - 1)))

    def test_nearly_closed(self):
        book = fixture("near_closed")
        values = {"A": Q(10**6)}
        self.assertEqual(apply_terms(book, book.base(), values), values)
        self.assertEqual(outside_shares(book)["A", "equity"], Q(1, 10**6))

    def test_priority_boundary(self):
        book = fixture("priority")
        vault = next(v for v in book.vaults if v.name == "Issuer")
        self.assertEqual(waterfall(vault, Q(6), frozenset()),
                         {"penalty": 0, "senior": 6, "junior": 0, "equity": 0})
        self.assertEqual(waterfall(vault, Q(8), frozenset({"default"})),
                         {"penalty": 5, "senior": 3, "junior": 0, "equity": 0})

    def test_waterfall_conserves_resources(self):
        book = fixture("priority")
        vault = next(v for v in book.vaults if v.name == "Issuer")
        for cents in range(310):
            gross = Q(cents, 10)
            for flags in (frozenset(), frozenset({"default"})):
                values = waterfall(vault, gross, flags).values()
                self.assertTrue(all(v >= 0 for v in values))
                self.assertEqual(sum(values), gross)

    def test_horizon_boundaries(self):
        book = fixture("locked")
        for day, total in ((0, 2), (29, 2), (30, Q(151, 2)), (90, Q(151, 2))):
            self.assertEqual(sum(external_resources(book, book.base(), day).values()), total)
        self.assertEqual(sum(external_resources(book, book.base()).values()), 100)

    def test_derivatives(self):
        book = fixture("options")
        for price, expected in ((0, 48), (8, 32), (9, 28), (10, 27), (12, 25), (20, 49)):
            actual = sum(proceeds(p, Q(price)) for p in book.primitives)
            self.assertEqual(actual, expected)

    def test_invalid_horizon(self):
        book = fixture("closed")
        with self.assertRaises(ValueError):
            external_resources(book, book.base(), -1)

    def test_invalid_price(self):
        book = fixture("locked")
        with self.assertRaises(ValueError):
            book.validate_state(State((("FAST", Q(-1)), ("SLOW", Q(2))), ()))

    def test_scenario_does_not_mutate_base(self):
        book = fixture("options")
        new = book.base().bumped("INDEX", Q(11, 10))
        self.assertEqual(dict(new.prices)["INDEX"], 11)
        self.assertEqual(dict(book.base().prices)["INDEX"], 10)
