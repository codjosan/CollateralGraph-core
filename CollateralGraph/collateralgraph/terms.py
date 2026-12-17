"""Local contract terms. No global solving or iteration takes place here."""
from fractions import Fraction as Q

from .schema import Book, Primitive, State, Vault, require


def settlement(position: Primitive, price: Q) -> Q:
    strike = position.strike
    if position.kind == "spot":
        amount = price
    elif position.kind == "loan":
        amount = min(price, strike)
    elif position.kind == "call":
        amount = max(Q(0), price - strike)
    elif position.kind == "put":
        amount = max(Q(0), strike - price)
    else:
        raise ValueError(position.kind)
    return position.units * amount


def proceeds(position: Primitive, price: Q, day: int | None = None) -> Q:
    mark = settlement(position, price)
    if day is None:
        return mark
    require(type(day) is int and day >= 0, "invalid horizon")
    return mark * position.recovery if day >= position.available_day else Q(0)


def waterfall(vault: Vault, gross: Q, events: frozenset[str]) -> dict[str, Q]:
    require(gross >= 0, "negative vault resources")
    payouts = {}
    remaining = gross
    for band in vault.bands:
        if band.face is None:
            paid = remaining
        elif band.event is None or band.event in events:
            paid = min(remaining, band.face)
        else:
            paid = Q(0)
        payouts[band.name] = paid
        remaining -= paid
    return payouts


def external_resources(book: Book, state: State, day: int | None = None) -> dict[str, Q]:
    book.validate_state(state)
    if day is not None:
        require(type(day) is int and day >= 0, "invalid horizon")
    prices = dict(state.prices)
    result = {v.name: Q(0) for v in book.vaults}
    for p in book.primitives:
        result[p.owner] += proceeds(p, prices[p.asset], day)
    return result


def outside_shares(book: Book) -> dict[tuple[str, str], Q]:
    outside = {(v.name, b.name): Q(1) for v in book.vaults for b in v.bands}
    for s in book.stakes:
        outside[s.issuer, s.band] -= s.share
    return outside


def apply_terms(book: Book, state: State, gross: dict[str, Q],
                day: int | None = None) -> dict[str, Q]:
    """One application of the valuation map for manual inspection."""
    result = external_resources(book, state, day)
    flags = frozenset(state.events)
    bands = {v.name: waterfall(v, gross[v.name], flags) for v in book.vaults}
    for s in book.stakes:
        result[s.owner] += s.share * bands[s.issuer][s.band]
    return result
