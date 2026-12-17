from dataclasses import replace
from random import Random
from unittest import TestCase

from collateralgraph.benchmark import permuted
from collateralgraph.generator import PROFILES, generate
from collateralgraph.graph import components, dependency_graph
from tests.common import fixture


def slow_components(book):
    """Independent small-graph oracle using mutual reachability."""
    edges = dependency_graph(book)
    reachable = {}
    for node in edges:
        stack, seen = [node], set()
        while stack:
            current = stack.pop()
            if current not in seen:
                seen.add(current)
                stack.extend(edges[current])
        reachable[node] = seen
    return {tuple(sorted(n for n in edges if n in reach and start in reachable[n]))
            for start, reach in reachable.items()}


class GraphMilestone(TestCase):
    def test_direction(self):
        self.assertEqual(components(fixture("priority")), (("Issuer",), ("Fund",)))

    def test_closed_and_isolated(self):
        self.assertEqual(components(fixture("closed")), (("A","B"), ("C",)))

    def test_reachability_and_topology(self):
        for seed in (0, 1, 19, 42):
            book = generate(seed, PROFILES["small"])
            order = components(book)
            self.assertEqual(set(order), slow_components(book))
            self.assertEqual(sum(map(len, order)), len(book.vaults))
            indices = {n: i for i, group in enumerate(order) for n in group}
            for s in book.stakes:
                self.assertLessEqual(indices[s.issuer], indices[s.owner])
            self.assertEqual(order, components(permuted(book)))

    def test_permutations_of_rows(self):
        book = fixture("mixed_bounds")
        for seed in range(7):
            rng = Random(seed)
            stakes = list(book.stakes)
            rng.shuffle(stakes)
            self.assertEqual(components(replace(book, stakes=tuple(stakes))), (("A","B"),))
