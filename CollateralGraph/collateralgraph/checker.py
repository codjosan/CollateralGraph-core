"""Independent verification boundary. Callers provide untrusted JSON data.

Use only the standard library, schema and serialization primitives here.
Reconstruct terms, ranks and extremality witnesses independently. Reject
incomplete proofs and raise InvalidCertificate for malformed data.
"""
from .schema import Book, State


class InvalidCertificate(ValueError):
    pass


def verify(book: Book, state: State, day: int | None, wire: dict) -> None:
    """Return None on success. Do not call the valuation engine or its helpers."""
    raise NotImplementedError("implement independent exact certificate verification")
