from dataclasses import replace
from fractions import Fraction as Q
import json
from random import Random
from unittest import TestCase

from collateralgraph.checker import verify
from collateralgraph.clearing import clear
from collateralgraph.generator import PROFILES, generate, planted, shocks
from collateralgraph.linear import solve_system
from collateralgraph.reporting import exposure, withdraw
from tests.common import fixture


class InvarianceMilestone(TestCase):
    def test_coordinate_visit_order(self):
        for name in ("mutual", "bounded", "mixed_bounds", "asymptotic", "unequal_cycle"):
            b = fixture(name)
            state = b.base()
            reference = clear(b, state)
            for seed in range(6):
                order = [v.name for v in b.vaults]
                Random(seed).shuffle(order)
                proof = clear(b, state, visit_order=tuple(order))
                verify(b, state, None, json.loads(proof.canonical_json()))
                self.assertEqual(proof.least, reference.least)
                self.assertEqual(proof.greatest, reference.greatest)

    def test_invalid_visit_order(self):
        book = fixture("mixed_bounds")
        with self.assertRaises(ValueError):
            clear(book, book.base(), visit_order=("A", "A"))

    def test_change_currency_unit(self):
        b = fixture("priority")
        factor = Q(13, 7)
        b2 = replace(b,
            assets=tuple(replace(a, price=a.price * factor) for a in b.assets),
            primitives=tuple(replace(p, strike=p.strike * factor) for p in b.primitives),
            vaults=tuple(replace(v, ceiling=v.ceiling * factor,
                bands=tuple(replace(t, face=None if t.face is None else t.face * factor)
                            for t in v.bands)) for v in b.vaults))
        for events in ((), ("default",)):
            original = clear(b, replace(b.base(), events=events))
            rescaled = clear(b2, replace(b2.base(), events=events))
            self.assertEqual({k: x * factor for k, x in original.least.items()}, rescaled.least)
            self.assertEqual({k: x * factor for k, x in original.greatest.items()},
                             rescaled.greatest)

    def test_split_one_stake(self):
        b = fixture("mutual")
        s, *others = b.stakes
        s1 = replace(s, name="slice-1", share=s.share / 7)
        s2 = replace(s, name="slice-2", share=s.share * 6 / 7)
        other = replace(b, stakes=(*others, s1, s2)).validate()
        before = clear(b, b.base())
        after = clear(other, other.base())
        self.assertEqual(before.least, after.least)
        self.assertEqual(exposure(b, b.base(), before).by_asset,
                         exposure(other, other.base(), after).by_asset)

    def test_unequal_closed_cycle(self):
        b = fixture("unequal_cycle")
        proof = clear(b, b.base())
        family, = [c for c in proof.components if c["kind"] == "linear_family"]
        self.assertEqual(tuple(family["members"]), ("A","B"))
        self.assertEqual([[Q(v) for v in row] for row in family["kernel"]], [[2, 1]])
        self.assertEqual(proof.greatest, {"A": None, "B": None, "C": 7})
        verify(b, b.base(), None, json.loads(proof.canonical_json()))

    def test_shift_release_day(self):
        b = fixture("locked")
        other = replace(b, primitives=tuple(replace(p, available_day=p.available_day+4)
                                             for p in b.primitives))
        for day in (0, 7, 29, 30):
            left = withdraw(b, b.base(), day, clear(b, b.base()))
            right = withdraw(other, other.base(), day+4, clear(other, other.base()))
            self.assertEqual(left.cash, right.cash)

    def test_planted_singularity_across_books(self):
        for seed in (2, 5, 81):
            profile = PROFILES["full"]
            b = generate(seed, profile)
            for _, state in shocks(b, seed, 2):
                cert = clear(b, state)
                verify(b, state, None, json.loads(cert.canonical_json()))
                actual = {tuple(c["members"]) for c in cert.components
                          if c["kind"] == "linear_family"}
                self.assertEqual(actual, set(planted(profile)))


class LinearIdentities(TestCase):
    def test_constructed_rational_solutions(self):
        rng = Random(101)
        for n in range(1, 9):
            # Strict row diagonal dominance guarantees full rank.
            rows = []
            exact = tuple(Q(rng.randrange(-12, 13), rng.randrange(1, 6)) for _ in range(n))
            for i in range(n):
                row = [Q(rng.randrange(-4,5), rng.randrange(1,8)) for _ in range(n)]
                row[i] = 0
                row[i] = 1 + sum(abs(a) for a in row)
                rows.append(tuple(row))
            rng.shuffle(rows)
            rhs = tuple(sum(a*x for a, x in zip(row, exact)) for row in rows)
            result = solve_system(tuple(rows), rhs)
            self.assertEqual(result.particular, exact)
            self.assertEqual(result.kernel, ())
