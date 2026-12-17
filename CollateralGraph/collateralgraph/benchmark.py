"""Stream checked scenario records and retain one scenario in memory at a time."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from . import checker, clearing, reporting
from .audit import check_exposure, check_liquidity, check_shock, same
from .codec import book_data, compact, digest, state_data
from .generator import Profile, generate, planted, shocks
from .schema import Book


def permuted(book: Book) -> Book:
    return Book(tuple(reversed(book.assets)), tuple(reversed(book.events)),
                tuple(reversed(book.vaults)), tuple(reversed(book.primitives)),
                tuple(reversed(book.stakes)))


def starting_point(book, state, day=None):
    cert = clearing.clear(book, state, day)
    wire = json.loads(cert.canonical_json())
    checker.verify(book, state, day, wire)
    return cert


def run(seed: int, profile: Profile, save: Path | None = None) -> dict:
    started = perf_counter()
    book = generate(seed, profile)
    state = book.base()
    base = starting_point(book, state)
    check_exposure(book, state, base, reporting.exposure(book, state, base))
    # Require equality of economic endpoints on a reordered input book.
    reordered = starting_point(permuted(book), state)
    same((reordered.least, reordered.greatest), (base.least, base.greatest),
         "order independence")
    singular = {tuple(sorted(c["members"])) for c in base.components
                if c["kind"] == "linear_family"}
    same(singular, set(planted(profile)), "planted components")
    rolling = hashlib.sha256()
    rows = 0
    file = None
    tmp_path = None
    try:
        if save is not None:
            file = tempfile.NamedTemporaryFile(mode="w", dir=save.parent, delete=False,
                                               encoding="utf-8")
            tmp_path = Path(file.name)

        def record(kind, index, scenario, cert):
            nonlocal rows
            line = compact({"kind": kind, "index": index, "state": state_data(scenario),
                            "certificate": cert.wire()}) + "\n"
            rolling.update(line.encode())
            if file is not None:
                file.write(line)
            rows += 1

        record("base", 0, state, base)
        for index, stressed in shocks(book, seed, profile.shocks):
            cert = starting_point(book, stressed)
            flagged = {tuple(sorted(c["members"])) for c in cert.components
                       if c["kind"] == "linear_family"}
            same(flagged, singular, "scenario singular flags")
            report = reporting.shock(book, state, stressed, base, cert)
            check_shock(book, state, stressed, base, cert, report)
            record("shock", index, stressed, cert)
        previous = None
        for day in (0, 7, 30, 90):
            result = reporting.withdraw(book, state, day, base)
            cert = result.certificate
            checker.verify(book, state, day, json.loads(cert.canonical_json()))
            check_liquidity(book, state, day, base, result)
            if previous is not None and any(result.cash[k] < previous[k] for k in previous):
                raise ValueError("longer horizon reduced an investor payment")
            previous = result.cash
            record("withdrawal", day, state, cert)
        same(rows, 1 + profile.shocks + 4, "record count")
        if file is not None:
            file.close()
            os.replace(tmp_path, save)
            tmp_path = None
    finally:
        if file is not None:
            file.close()
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return {
        "seed": seed, "profile": asdict(profile), "book_sha256": digest(book_data(book)),
        "planted_families": len(singular), "certified_records": rows,
        "stream_sha256": rolling.hexdigest(), "elapsed_seconds": round(perf_counter()-started, 3),
    }
