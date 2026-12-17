import json
from fractions import Fraction as Q

from collateralgraph import checker, clearing
from tests.common import fixture


def valued(name, state=None, day=None):
    book = fixture(name)
    state = book.base() if state is None else state
    proof = clearing.clear(book, state, day)
    return book, state, proof


def certified(name, state=None, day=None):
    book, state, proof = valued(name, state, day)
    checker.verify(book, state, day, json.loads(proof.canonical_json()))
    return book, state, proof


def fractions(*rows):
    return tuple(tuple(Q(x) for x in row) for row in rows)
