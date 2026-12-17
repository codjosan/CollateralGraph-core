"""Read back a benchmark stream and verify against freshly generated inputs."""
import hashlib
import json
from itertools import zip_longest
from pathlib import Path

from . import checker
from .codec import compact, state_data
from .generator import Profile, generate, shocks


def read_stream(seed: int, profile: Profile, source: Path) -> dict:
    book = generate(seed, profile)
    base = book.base()

    def expected():
        yield "base", 0, base, None
        for i, state in shocks(book, seed, profile.shocks):
            yield "shock", i, state, None
        for day in (0, 7, 30, 90):
            yield "withdrawal", day, base, day

    count = 0
    checksum = hashlib.sha256()
    with source.open("rb") as stream:
        for row, spec in zip_longest(stream, expected()):
            if spec is None or row is None:
                raise ValueError(f"wrong record count at row {count + 1}")
            kind, index, state, horizon = spec
            record = json.loads(row)
            if (record["kind"], record["index"]) != (kind, index):
                raise ValueError(f"wrong record identity at row {count + 1}")
            if compact(record["state"]) != compact(state_data(state)):
                raise ValueError(f"unexpected settlement state at row {count + 1}")
            checker.verify(book, state, horizon, record["certificate"])
            count += 1
            checksum.update(row)
    return {"certified_records": count, "stream_sha256": checksum.hexdigest()}
