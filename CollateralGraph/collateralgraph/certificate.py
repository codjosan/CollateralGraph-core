"""Wire envelope. Proof contents are defined by the completed engine."""
from dataclasses import dataclass
from fractions import Fraction as Q

from .codec import book_data, compact, digest, state_data
from .schema import Book, State


@dataclass(frozen=True)
class Certificate:
    book_hash: str
    state_hash: str
    day: int | None
    least: dict[str, Q]
    # None denotes an unbounded coordinate in a consistent closed linear SCC.
    greatest: dict[str, Q | None]
    # Each component identifies its members, type and locally checkable proof.
    components: tuple[dict, ...]

    def wire(self) -> dict:
        return {
            "version": 1,
            "book_hash": self.book_hash,
            "state_hash": self.state_hash,
            "day": self.day,
            "least": self.least,
            "greatest": self.greatest,
            "components": self.components,
        }

    def canonical_json(self) -> str:
        return compact(self.wire())


def context(book: Book, state: State) -> tuple[str, str]:
    return digest(book_data(book)), digest(state_data(state))
