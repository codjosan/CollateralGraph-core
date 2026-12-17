"""End-investor reporting. Owner keys are (issuer, band) pairs."""
from dataclasses import dataclass
from fractions import Fraction as Q

from .certificate import Certificate
from .schema import Book, State

Investor = tuple[str, str]


@dataclass(frozen=True)
class Exposure:
    # Monetary contribution of each reference asset to each outside band.
    by_asset: dict[tuple[Investor, str], Q]
    investor_marks: dict[Investor, Q]
    vault_assets: dict[tuple[str, str], Q]
    valuation: Certificate


@dataclass(frozen=True)
class Shock:
    investor_change: dict[Investor, Q]
    external_change: Q
    baseline: Certificate
    stressed: Certificate


@dataclass(frozen=True)
class Withdrawal:
    mark: dict[Investor, Q]
    cash: dict[Investor, Q]
    shortfall: dict[Investor, Q]
    marked: Certificate
    certificate: Certificate


def exposure(book: Book, state: State, certificate: Certificate) -> Exposure:
    """Look through each vault using pro rata mixing of its incoming asset lots."""
    raise NotImplementedError("implement exact outside-holder exposure")


def shock(book: Book, before: State, after: State,
          baseline: Certificate, stressed: Certificate) -> Shock:
    """Full revaluation on the least branch, including reprioritised liabilities."""
    raise NotImplementedError("implement reconciled shock attribution")


def withdraw(book: Book, state: State, day: int, marked: Certificate) -> Withdrawal:
    """Simultaneous full redemption from scratch at this horizon, on the least branch."""
    raise NotImplementedError("implement realizable-cash clearing and shortfall")
