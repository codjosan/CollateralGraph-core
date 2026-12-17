from fractions import Fraction as Q
from unittest import TestCase

from collateralgraph.codec import book_data, digest, state_data
from collateralgraph.generator import PROFILES, generate, planted, shocks
from collateralgraph.graph import dependency_graph
from collateralgraph.terms import apply_terms


class GeneratorTests(TestCase):
    def test_profiles(self):
        for name, profile in PROFILES.items():
            with self.subTest(name=name):
                book = generate(17, profile)
                self.assertEqual(len(book.vaults), profile.vaults)
                self.assertEqual(len(book.assets), profile.assets)
                self.assertEqual(len(book.primitives) + len(book.stakes), profile.positions)
                self.assertEqual({p.kind for p in book.primitives}, {"call", "put", "spot", "loan"})

    def test_seed17_fingerprint(self):
        profile = PROFILES["full"]
        book = generate(17, profile)
        self.assertEqual(digest(book_data(book)),
                         "02c68ada3af479226eb8145bd9c22b6a79c03aaa5e7abb54b59ad44f4beccf10")
        fingerprints = [digest(state_data(s)) for _, s in shocks(book, 17, profile.shocks)]
        self.assertEqual(digest(fingerprints),
                         "b9b43e83e56729eb1554611281e79dab45ca9f37cd325cc73c0279f6736ac6cb")

    def test_across_seeds(self):
        for seed in (0, 4, 17, 83, -1):
            profile = PROFILES["full"]
            book = generate(seed, profile)
            graph = dependency_graph(book)
            for a, b in planted(profile):
                self.assertEqual(graph[a], (b,))
                self.assertEqual(graph[b], (a,))
                self.assertFalse(any(p.owner in (a,b) for p in book.primitives))

    def test_bounds_for_benchmark_states(self):
        book = generate(17, PROFILES["small"])
        upper = {v.name: v.ceiling or Q(0) for v in book.vaults}
        for _, state in shocks(book, 17, 8):
            result = apply_terms(book, state, upper)
            self.assertTrue(all(result[k] <= upper[k] for k in upper))

    def test_different_seed_changes_book(self):
        profile = PROFILES["tiny"]
        self.assertNotEqual(generate(1, profile), generate(2, profile))

    def test_independent_shocks(self):
        book = generate(37, PROFILES["small"])
        base = dict(book.base().prices)
        for i, state in shocks(book, 37, 50):
            book.validate_state(state)
            self.assertLessEqual(sum(base[a] != p for a, p in state.prices), 1)
