from collections.abc import Iterable, Mapping
from typing import Any

import justetf_scraping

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


class JustEtf(Provider):
    """ETFs, identified by their ISIN."""

    def supports(self, asset_id: str) -> bool:
        return is_isin(asset_id)

    def fetch_info(self, asset_id: str) -> AssetInfo:
        etf = justetf_scraping.get_etf_overview(asset_id, include_gettex=False)
        return AssetInfo(
            id=asset_id,
            name=etf["name"] or asset_id,
            type=AssetType.ETF,
            isin=asset_id,
            ticker=next((item["ticker"] or "" for item in etf["listings"]), ""),
            countries=_to_parts(etf["countries"]),
            sectors=_to_parts(etf["sectors"]),
            holdings=tuple(
                Holding(entry["name"], entry["percentage"] / 100, entry.get("isin"))
                for entry in etf["top_holdings"]
            ),
        )

    def fetch_history(self, asset_id: str) -> PriceHistory:
        chart = justetf_scraping.load_chart(asset_id)
        return PriceHistory(chart["quote_with_reinvested_dividends"], "EUR")

    def list_assets(self) -> list[AssetSummary]:
        """Largest ETFs first."""
        etfs = justetf_scraping.load_overview().sort_values("size", ascending=False)
        table = etfs[["name", "ticker"]].astype(object).fillna("")
        return [
            AssetSummary(id=isin, name=name, ticker=ticker, isin=isin)
            for isin, name, ticker in table.itertuples()
        ]


def _to_parts(entries: Iterable[Mapping[str, Any]]) -> tuple[Part, ...]:
    return tuple(Part(entry["name"], entry["percentage"] / 100) for entry in entries)
