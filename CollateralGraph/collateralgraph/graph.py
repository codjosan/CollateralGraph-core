"""Dependency graph. An issuer must clear before its outside component owners."""
from .schema import Book


def dependency_graph(book: Book) -> dict[str, tuple[str, ...]]:
    targets = {v.name: set() for v in book.vaults}
    for s in book.stakes:
        targets[s.issuer].add(s.owner)
    return {source: tuple(sorted(targets[source])) for source in sorted(targets)}


def components(book: Book) -> tuple[tuple[str, ...], ...]:
    """Return SCCs in dependency order, sorted within each component.

    Break ties by the alphabetically smallest available component tuple.
    Include singletons even when they have no self-edge.
    """
    raise NotImplementedError("implement SCC decomposition and condensation order")
