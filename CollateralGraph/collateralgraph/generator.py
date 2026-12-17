"""Deterministic portfolios and a streaming sequence of single-asset shocks."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
from typing import Iterator

from .schema import Asset, Band, Book, Primitive, Stake, State, Vault


class Stream:
    """Counter-based draws keep workbook and scenario seeds independent."""
    def __init__(self, seed: int, label: str):
        self.key = f"cg1/{seed}/{label}/"
        self.index = 0

    def pick(self, count: int) -> int:
        data = (self.key + str(self.index)).encode("ascii")
        self.index += 1
        return int.from_bytes(sha256(data).digest()[:8], "big") % count


@dataclass(frozen=True)
class Profile:
    vaults: int
    assets: int
    positions: int
    shocks: int


PROFILES = {
    "tiny": Profile(8, 4, 40, 8),
    "small": Profile(32, 10, 160, 64),
    "full": Profile(200, 40, 1000, 2000),
}


def block_names(block: int) -> tuple[str, ...]:
    return tuple(f"V{block * 4 + i:03}" for i in range(4))


def planted(profile: Profile) -> tuple[tuple[str, ...], ...]:
    """The injection manifest is for benchmark audits only."""
    return tuple(block_names(b)[:2] for b in range(0, profile.vaults // 4, 13))


def generate(seed: int, profile: Profile) -> Book:
    if profile.vaults % 4 or profile.vaults < 4 or profile.assets < 1:
        raise ValueError("use complete four-vault blocks and a nonempty asset set")
    stream = Stream(seed, "terms")
    assets = tuple(Asset(f"A{i:02}", Q(10 + stream.pick(91))) for i in range(profile.assets))
    residual = Band("equity", None)
    vaults, stakes, eligible = [], [], []
    last_regular = None

    def stake(owner, issuer, band, share):
        stakes.append(Stake(f"S{len(stakes):04}", owner, issuer, band, share))

    for block in range(profile.vaults // 4):
        a, b, c, d = names = block_names(block)
        if block % 13 == 0:
            vaults.extend(Vault(n, (residual,), None) for n in (a, b))
            vaults.append(Vault(c, (Band("note", Q(12)), residual), Q(12)))
            vaults.append(Vault(d, (residual,), Q(10**8)))
            stake(a, b, "equity", Q(1))
            stake(b, a, "equity", Q(1))
            stake(c, c, "note", Q(1))
            eligible.append(d)
            continue
        for i, name in enumerate(names):
            bands = ((Band("priority", Q(75 + stream.pick(100)), "stress"),
                      Band("loan", Q(50)), residual) if i == 0 else (residual,))
            vaults.append(Vault(name, bands, Q(10**8)))
            eligible.append(name)
        stake(a, b, "equity", Q(1, 4))
        stake(b, c, "equity", Q(1, 2))
        stake(c, d, "equity", Q(1, 4))
        stake(d, a, "loan", Q(1, 2))
        if last_regular is not None:
            stake(a, last_regular, "equity", Q(1, 8))
        last_regular = d
    primitives = []
    count = profile.positions - len(stakes)
    if count < len(eligible):
        raise ValueError("too few positions to seed the external books")
    kinds = ("spot", "loan", "call", "put")
    for i in range(count):
        asset = assets[stream.pick(len(assets))]
        kind = kinds[i % 4]
        strike = Q(0) if kind == "spot" else asset.price * Q(7 + stream.pick(7), 10)
        primitives.append(Primitive(
            f"P{i:04}", eligible[i % len(eligible)], asset.name, kind,
            Q(1 + stream.pick(13), 1 + stream.pick(5)), strike,
            (0, 1, 7, 30, 90)[stream.pick(5)], Q(80 + stream.pick(21), 100),
        ))
    return Book(assets, ("stress",), tuple(vaults), tuple(primitives), tuple(stakes)).validate()


def shocks(book: Book, seed: int, count: int) -> Iterator[tuple[int, State]]:
    """Each scenario is relative to the base, never to the previous shock."""
    stream = Stream(seed, "shocks")
    base = book.base()
    for index in range(count):
        asset = base.prices[stream.pick(len(base.prices))][0]
        factor = Q(5500 + stream.pick(9001), 10000)
        state = base.bumped(asset, factor)
        flags = ("stress",) if stream.pick(3) == 0 else ()
        yield index, State(state.prices, flags)
