"""Immutable terms and settlement states. Every monetary input is an exact rational."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
from typing import Iterable


def rational(value: object) -> Q:
    if type(value) not in (str, int, Q):
        raise ValueError(f"expected integer or fraction string, received {value!r}")
    return Q(value)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def unique(items: Iterable[str], label: str) -> set[str]:
    rows = list(items)
    require(all(type(item) is str and item.strip() for item in rows), f"empty {label}")
    require(len(rows) == len(set(rows)), f"duplicate {label}")
    return set(rows)


@dataclass(frozen=True)
class Asset:
    name: str
    price: Q


@dataclass(frozen=True)
class Band:
    """Face paid ahead of the next band. A missing face denotes the residual."""
    name: str
    face: Q | None
    event: str | None = None


@dataclass(frozen=True)
class Vault:
    name: str
    bands: tuple[Band, ...]
    ceiling: Q | None


@dataclass(frozen=True)
class Primitive:
    """A claim on a counterparty outside the book, settled in the chosen state."""
    name: str
    owner: str
    asset: str
    kind: str
    units: Q
    strike: Q
    available_day: int
    recovery: Q


@dataclass(frozen=True)
class Stake:
    """Fraction of one issuer band owned by another vault."""
    name: str
    owner: str
    issuer: str
    band: str
    share: Q


@dataclass(frozen=True)
class State:
    prices: tuple[tuple[str, Q], ...]
    events: tuple[str, ...]

    def bumped(self, asset: str, factor: Q) -> State:
        require(asset in dict(self.prices), f"unknown asset {asset}")
        require(type(factor) in (Q, int) and factor >= 0, "invalid shock factor")
        return State(tuple((a, p * factor if a == asset else p) for a, p in self.prices),
                     self.events)


@dataclass(frozen=True)
class Book:
    assets: tuple[Asset, ...]
    events: tuple[str, ...]
    vaults: tuple[Vault, ...]
    primitives: tuple[Primitive, ...]
    stakes: tuple[Stake, ...]

    def base(self) -> State:
        return State(tuple(sorted((a.name, a.price) for a in self.assets)), ())

    def validate_state(self, state: State) -> None:
        assets = unique((a for a, _ in state.prices), "scenario asset")
        require(assets == {a.name for a in self.assets}, "incomplete scenario prices")
        for _, price in state.prices:
            require(type(price) in (int, Q) and price >= 0, "invalid scenario price")
        flags = unique(state.events, "scenario event")
        require(flags <= set(self.events), "unknown scenario event")

    def validate(self) -> Book:
        assets = unique((a.name for a in self.assets), "asset")
        flags = unique(self.events, "event")
        vaults = unique((v.name for v in self.vaults), "vault")
        require(bool(assets and vaults), "book needs assets and vaults")
        unique((p.name for p in (*self.primitives, *self.stakes)), "position")
        self.validate_state(self.base())
        bands = set()
        for v in self.vaults:
            unique((b.name for b in v.bands), "band")
            require(bool(v.bands), "empty waterfall")
            require(v.bands[-1].face is None, "last band must be residual")
            require(v.bands[-1].event is None, "residual must be unconditional")
            require(v.ceiling is None or type(v.ceiling) in (Q, int) and v.ceiling >= 0,
                    "invalid ceiling")
            for b in v.bands[:-1]:
                require(type(b.face) in (Q, int) and b.face >= 0, "invalid band face")
                require(b.event is None or b.event in flags, "unknown liability event")
            bands.update((v.name, b.name) for b in v.bands)
        for p in self.primitives:
            require(p.owner in vaults and p.asset in assets, "unknown primitive reference")
            require(p.kind in {"spot", "loan", "call", "put"}, "unknown instrument")
            require(all(type(x) in (Q, int) for x in (p.units, p.strike, p.recovery)),
                    "inexact position terms")
            require(p.units >= 0 and p.strike >= 0, "negative position terms")
            require(p.kind != "spot" or p.strike == 0, "spot strike must be zero")
            require(type(p.available_day) is int and p.available_day >= 0, "invalid release day")
            require(0 <= p.recovery <= 1, "invalid liquidation recovery")
        owned: dict[tuple[str, str], Q] = {}
        for s in self.stakes:
            key = s.issuer, s.band
            require(s.owner in vaults and key in bands, "unknown stake reference")
            require(type(s.share) in (Q, int) and 0 < s.share <= 1, "invalid share")
            owned[key] = owned.get(key, Q(0)) + s.share
            require(owned[key] <= 1, "band owned above 100 percent")
        return self
