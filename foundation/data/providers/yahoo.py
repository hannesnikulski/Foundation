import pandas as pd
import yfinance as yf

from foundation.assets import (
    AssetInfo,
    AssetSummary,
    AssetType,
    Holding,
    Part,
    PriceHistory,
    is_isin,
)
from foundation.data.providers.base import Provider
from foundation.data.providers.yahoo_sectors import translate_sector

# Yahoo quotes some exchanges in a hundredth of the currency, e.g. pence.
SUBUNITS = {"GBp": "GBP", "ZAc": "ZAR", "ILA": "ILS"}


class YahooFinance(Provider):
    """Stocks, identified by their Yahoo symbol, e.g. SAP.DE."""

    def supports(self, asset_id: str) -> bool:
        return not is_isin(asset_id)  # symbols have no fixed format

    def fetch_info(self, asset_id: str) -> AssetInfo:
        info = yf.Ticker(asset_id).info
        name = info.get("longName") or info.get("shortName")
        if not name:
            raise LookupError(f"Yahoo Finance does not know {asset_id}")
        sector = translate_sector(info.get("sectorKey"), info.get("industryKey"))
        return AssetInfo(
            id=asset_id,
            name=name,
            type=AssetType.STOCK,
            ticker=asset_id,
            countries=_whole(info.get("country")),
            sectors=_whole(sector),
            holdings=(Holding(name, 1.0, asset_id),),
        )

    def fetch_history(self, asset_id: str) -> PriceHistory:
        prices, currency = _fetch_prices(asset_id)
        if currency in SUBUNITS:
            prices, currency = prices / 100, SUBUNITS[currency]
        if currency != "EUR":
            prices = _convert_to_eur(prices, currency)
        return PriceHistory(prices, "EUR")

    def search(self, query: str) -> list[AssetSummary]:
        quotes = yf.Search(query, max_results=10, news_count=0).quotes
        return [
            AssetSummary(
                id=quote["symbol"],
                name=quote.get("longname") or quote.get("shortname") or quote["symbol"],
                ticker=quote["symbol"],
                exchange=quote.get("exchDisp", ""),
                # Yahoo never returns the ISIN, but it can search for one.
                isin=query if is_isin(query) else None,
            )
            for quote in quotes
            if quote.get("quoteType") == "EQUITY"
        ]

    def find(self, identifier: str) -> AssetSummary | None:
        """Also accepts the ISIN of a stock."""
        if is_isin(identifier):  # the main listing comes first
            return next(iter(self.search(identifier)), None)
        return super().find(identifier)


def _whole(name: str | None) -> tuple[Part, ...]:
    return (Part(name, 1.0),) if name else ()


def _convert_to_eur(prices: pd.Series, currency: str) -> pd.Series:
    # Units of the currency per EUR. The opposite rate lacks a history for some
    # currencies.
    rates, _ = _fetch_prices(f"EUR{currency}=X")
    # Days before the first exchange rate can't be converted.
    return (prices / rates.reindex(prices.index, method="ffill")).dropna()


def _fetch_prices(symbol: str) -> tuple[pd.Series, str]:
    """Daily closing prices with dividends reinvested, and their currency."""
    ticker = yf.Ticker(symbol)
    history = ticker.history(period="max", auto_adjust=False)
    if history.empty:
        raise LookupError(f"Yahoo Finance has no prices for {symbol}")
    history = history.dropna(subset="Close")
    prices = _reinvest_dividends(history["Close"], history["Dividends"])
    prices.index = pd.DatetimeIndex(prices.index).tz_localize(None).normalize()
    return prices, ticker.history_metadata["currency"]


def _reinvest_dividends(prices: pd.Series, dividends: pd.Series) -> pd.Series:
    """Lower all prices before a dividend by its share of the last price before it.

    Yahoo's own adjusted prices almost ignore dividends on exchanges that quote in
    pence or cents.
    """
    remaining = 1 - dividends / prices.shift()
    later = remaining.shift(-1, fill_value=1.0).fillna(1)
    return prices * later[::-1].cumprod()[::-1]
