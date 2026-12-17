"""Portfolio-level conservation checks used by the benchmark."""
from fractions import Fraction as Q

from .certificate import Certificate
from .reporting import Exposure, Investor, Shock, Withdrawal
from .schema import Book, State
from .terms import external_resources, outside_shares, proceeds, waterfall


class AuditError(ValueError):
    pass


def same(actual, expected, label):
    if actual != expected:
        raise AuditError(f"{label}: expected {expected!r}, received {actual!r}")


def investor_values(book: Book, state: State, amounts: dict[str, Q]) -> dict[Investor, Q]:
    shares = outside_shares(book)
    result = {}
    for v in book.vaults:
        for band, value in waterfall(v, amounts[v.name], frozenset(state.events)).items():
            share = shares[v.name, band]
            if share:
                result[v.name, band] = share * value
    return result


def check_exposure(book: Book, state: State, certificate: Certificate, result: Exposure):
    same(result.valuation, certificate, "exposure certificate")
    owners = investor_values(book, state, certificate.least)
    same(result.investor_marks, owners, "marked end investors")
    by_asset = {a.name: Q(0) for a in book.assets}
    by_owner = dict.fromkeys(owners, Q(0))
    prices = dict(state.prices)
    for (owner, asset), value in result.by_asset.items():
        if owner not in owners or asset not in by_asset or value < 0:
            raise AuditError("invalid exposure cell")
        by_asset[asset] += value
        by_owner[owner] += value
    expected = dict.fromkeys(by_asset, Q(0))
    for p in book.primitives:
        expected[p.asset] += proceeds(p, prices[p.asset])
    same(by_owner, owners, "look-through row sums")
    same(by_asset, expected, "look-through column sums")
    check_asset_routing(book, state, certificate, result)


def check_asset_routing(book: Book, state: State, certificate: Certificate, result: Exposure):
    """Check the per-vault asset witness, including the routing of stakes."""
    gross = certificate.least
    assets = {a.name for a in book.assets}
    flags = frozenset(state.events)
    bands = {v.name: waterfall(v, gross[v.name], flags) for v in book.vaults}
    witness = result.vault_assets
    for (owner, asset), amount in witness.items():
        if owner not in gross or asset not in assets or amount < 0:
            raise AuditError("invalid vault-by-asset witness")
    external = {}
    prices = dict(state.prices)
    for p in book.primitives:
        key = p.owner, p.asset
        external[key] = external.get(key, Q(0)) + proceeds(p, prices[p.asset])
    reconstructed = external.copy()

    def mix(issuer, asset):
        if not gross[issuer]:
            return Q(0)
        return witness.get((issuer, asset), Q(0)) / gross[issuer]

    for s in book.stakes:
        stake_mark = s.share * bands[s.issuer][s.band]
        for asset in assets:
            key = s.owner, asset
            reconstructed[key] = reconstructed.get(key, Q(0)) + stake_mark * mix(s.issuer, asset)
    for owner, amount in gross.items():
        row = [witness.get((owner, a), Q(0)) for a in assets]
        same(sum(row), amount, f"vault mix sum {owner}")
        for asset in assets:
            key = owner, asset
            same(witness.get(key, Q(0)), reconstructed.get(key, Q(0)), f"vault asset {key}")
    for investor, value in result.investor_marks.items():
        for asset in assets:
            cell = result.by_asset.get((investor, asset), Q(0))
            same(cell, value * mix(investor[0], asset), f"investor asset {investor}/{asset}")


def check_shock(book: Book, before: State, after: State, initial: Certificate,
                final: Certificate, report: Shock):
    same(report.baseline, initial, "baseline certificate")
    same(report.stressed, final, "stressed certificate")
    left = investor_values(book, before, initial.least)
    right = investor_values(book, after, final.least)
    same(report.investor_change, {k: right[k] - left[k] for k in left},
         "per-investor changes")
    external = sum(external_resources(book, after).values()) - sum(
        external_resources(book, before).values())
    same(report.external_change, external, "external change")
    same(sum(report.investor_change.values()), external, "shock conservation")


def check_liquidity(book: Book, state: State, day: int, base: Certificate, result: Withdrawal):
    same(result.marked, base, "marked certificate")
    marked = investor_values(book, state, base.least)
    paid = investor_values(book, state, result.certificate.least)
    same(result.mark, marked, "withdrawal marks")
    same(result.cash, paid, "cash by investor")
    same(result.shortfall, {k: marked[k] - paid[k] for k in marked}, "cash shortfalls")
    if any(value < 0 for value in result.shortfall.values()):
        raise AuditError("cash exceeds the mark")
    same(sum(paid.values()), sum(external_resources(book, state, day).values()),
         "external cash conservation")
