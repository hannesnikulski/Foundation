"""What the app knows about an asset, independent of where the data comes from."""

import re
from dataclasses import dataclass
from enum import StrEnum

import pandas as pd


class AssetType(StrEnum):
    ETF = "ETF"
    FUND = "Fund"
    STOCK = "Stock"


@dataclass(frozen=True)
class AssetSummary:
    """An asset in a list or a search result."""

    id: str  # the ISIN of an ETF, the symbol of a stock
    name: str
    ticker: str = ""
    exchange: str = ""
    isin: str | None = None


@dataclass(frozen=True)
class Part:
    """A country or sector that an asset is invested in."""

    name: str
    share: float  # of the asset, between 0 and 1


@dataclass(frozen=True)
class Holding(Part):
    """A company that an asset is invested in."""

    id: str | None = None  # ISIN or symbol


@dataclass(frozen=True)
class AssetInfo:
    """Master data and composition. The parts are empty if there is no data."""

    id: str
    name: str
    type: AssetType
    isin: str | None = None
    ticker: str = ""
    countries: tuple[Part, ...] = ()
    sectors: tuple[Part, ...] = ()
    holdings: tuple[Holding, ...] = ()


@dataclass(frozen=True)
class PriceHistory:
    """Daily prices with dividends reinvested: dates without time zone, oldest first."""

    quotes: pd.Series
    currency: str


def is_isin(text: str) -> bool:
    return re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", text) is not None
