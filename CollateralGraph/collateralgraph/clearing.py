"""Valuation entry point."""
from .certificate import Certificate
from .schema import Book, State


def clear(book: Book, state: State, day: int | None = None, *,
          visit_order: tuple[str, ...] | None = None) -> Certificate:
    """Compute both extremal marks on the admissible domain.

    An optional permutation sets the order of coordinate visits within SCCs.
    Validate it as a permutation of all vault IDs.
    Clear dependencies before holders. Separate an unbounded closed linear
    family from bounded nonlinear multiplicity. Exact equality is mandatory.
    """
    raise NotImplementedError("implement certified linear and waterfall clearing")
