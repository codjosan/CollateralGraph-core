"""Portable JSON format and stable input fingerprints."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

from .schema import Asset, Band, Book, Primitive, Stake, State, Vault, rational


def encode(value):
    if isinstance(value, Fraction):
        return str(value)
    raise TypeError(type(value).__name__)


def compact(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=encode,
                      allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(compact(value).encode()).hexdigest()


def book_data(book: Book) -> dict:
    data = asdict(book)
    for name in ("assets", "vaults", "primitives", "stakes"):
        data[name] = sorted(data[name], key=lambda item: item["name"])
    for asset in data["assets"]:
        asset["price"] = str(rational(asset["price"]))
    for vault in data["vaults"]:
        if vault["ceiling"] is not None:
            vault["ceiling"] = str(rational(vault["ceiling"]))
        for band in vault["bands"]:
            if band["face"] is not None:
                band["face"] = str(rational(band["face"]))
    for p in data["primitives"]:
        for field in ("units", "recovery", "strike"):
            p[field] = str(rational(p[field]))
    for stake in data["stakes"]:
        stake["share"] = str(rational(stake["share"]))
    data["events"] = sorted(data["events"])
    return data


def state_data(state: State) -> dict:
    return {"prices": sorted((a, str(rational(p))) for a, p in state.prices),
            "events": sorted(state.events)}


def optional_q(value):
    return None if value is None else rational(value)


def parse(data: dict) -> Book:
    assets = tuple(Asset(a["name"], rational(a["price"])) for a in data["assets"])
    vaults = []
    for v in data["vaults"]:
        bands = tuple(Band(b["name"], optional_q(b["face"]), b.get("event"))
                      for b in v["bands"])
        vaults.append(Vault(v["name"], bands, optional_q(v.get("ceiling"))))
    primitives = tuple(Primitive(
        p["name"], p["owner"], p["asset"], p["kind"], rational(p["units"]),
        rational(p["strike"]), p["available_day"], rational(p["recovery"]),
    ) for p in data["primitives"])
    stakes = tuple(Stake(s["name"], s["owner"], s["issuer"], s["band"],
                         rational(s["share"])) for s in data["stakes"])
    return Book(assets, tuple(data["events"]), tuple(vaults), primitives, stakes).validate()


def read_book(path: Path) -> Book:
    return parse(json.loads(path.read_text(encoding="utf-8")))


def write_book(path: Path, book: Book) -> None:
    path.write_text(json.dumps(book_data(book), indent=2, default=encode) + "\n",
                    encoding="utf-8")
