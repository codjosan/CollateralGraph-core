"""Exact component solve with affine-family certificates."""
from dataclasses import dataclass
from fractions import Fraction as Q


@dataclass(frozen=True)
class AffineSolution:
    particular: tuple[Q, ...]
    kernel: tuple[tuple[Q, ...], ...]
    pivots: tuple[int, ...]


def solve_system(rows: tuple[tuple[Q, ...], ...], rhs: tuple[Q, ...]) -> AffineSolution:
    """Solve A x = b. Raise ValueError for inconsistent systems.

    Columns follow sorted vault IDs. Scan pivot columns left to right.
    In each basis vector set one free variable to one and the rest to zero.
    Set all free variables to zero in the particular solution.
    """
    raise NotImplementedError("implement exact elimination and a complete kernel")
