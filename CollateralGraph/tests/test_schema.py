import json
from dataclasses import replace
from fractions import Fraction as Q
from unittest import TestCase

from collateralgraph.benchmark import permuted
from collateralgraph.codec import book_data, compact, digest, parse
from collateralgraph.schema import Band, State, rational
from tests.common import ROOT, fixture


class InputTests(TestCase):
    def setUp(self):
        self.book = fixture("mutual")

    def test_exact_inputs(self):
        for x in (0.1, True, False, None):
            with self.subTest(x=x), self.assertRaises(ValueError):
                rational(x)
        self.assertEqual(rational("0.10"), Q(1, 10))

    def test_roundtrip(self):
        for path in (ROOT / "fixtures").glob("*.json"):
            with self.subTest(path=path):
                data = json.loads(path.read_text())
                self.assertEqual(json.loads(compact(book_data(parse(data)))), data)

    def test_permutations(self):
        self.assertEqual(digest(book_data(self.book)), digest(book_data(permuted(self.book))))

    def test_unknown_holder(self):
        s, *others = self.book.stakes
        with self.assertRaisesRegex(ValueError, "unknown stake"):
            replace(self.book, stakes=(replace(s, owner="missing"), *others)).validate()

    def test_overlapping_ownership(self):
        s = self.book.stakes[0]
        with self.assertRaisesRegex(ValueError, "above 100"):
            replace(self.book, stakes=(*self.book.stakes, replace(s, share=1, name="new"))).validate()

    def test_duplicate_id_across_position_types(self):
        p = replace(self.book.primitives[0], name=self.book.stakes[0].name)
        with self.assertRaisesRegex(ValueError, "duplicate position"):
            replace(self.book, primitives=(p,)).validate()

    def test_residual_order(self):
        v = replace(self.book.vaults[0], bands=(Band("residual", None), Band("note", Q(5))))
        with self.assertRaisesRegex(ValueError, "last band"):
            replace(self.book, vaults=(v,)).validate()

    def test_duplicate_asset_in_state(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.book.validate_state(State((("BOND", Q(1)), ("BOND", Q(2))), ()))

    def test_unknown_event(self):
        with self.assertRaisesRegex(ValueError, "unknown scenario event"):
            self.book.validate_state(replace(self.book.base(), events=("absent",)))

    def test_negative_share(self):
        with self.assertRaisesRegex(ValueError, "invalid share"):
            replace(self.book, stakes=(replace(self.book.stakes[0], share=Q(-1)),)).validate()

    def test_invalid_recovery(self):
        with self.assertRaisesRegex(ValueError, "recovery"):
            replace(self.book, primitives=(replace(self.book.primitives[0], recovery=2),)).validate()

    def test_integral_and_rational_marks_bind_to_same_book(self):
        replacement = tuple(replace(a, price=int(a.price)) for a in self.book.assets)
        other = replace(self.book, assets=replacement).validate()
        self.assertEqual(digest(book_data(self.book)), digest(book_data(other)))
