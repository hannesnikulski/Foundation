"""Recognises the same company in the data of different providers."""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import replace

from foundation.assets import AssetInfo, AssetType, Holding

# Endings that the providers write differently or leave out.
COMPANY_ENDINGS = {
    "a", "b", "c", "ab", "ag", "aktiengesellschaft",
    "and", "as", "asa", "co", "companies", "company",
    "corp", "corporation", "inc", "incorporated", "limited", "ltd",
    "nv", "oyj", "plc", "sa", "se", "spa",
}  # fmt: skip


def merge_companies(infos: Mapping[str, AssetInfo]) -> dict[str, AssetInfo]:
    """Give the holdings of ETFs the name and ID of a stock if it's the same company.

    Otherwise a stock that is also part of an ETF would be listed twice. Yahoo has
    no ISINs for stocks, so companies are recognised by their name.
    """
    stocks = _get_stocks(infos.values())
    return {
        asset: replace(
            info, holdings=tuple(_merge(holding, stocks) for holding in info.holdings)
        )
        for asset, info in infos.items()
    }


def _get_stocks(infos: Iterable[AssetInfo]) -> dict[str, Holding]:
    stocks: dict[str, Holding] = {}
    for info in infos:
        if info.type == AssetType.STOCK:
            for holding in info.holdings:
                stocks.setdefault(_simplify(holding.name), holding)
    return stocks


def _merge(holding: Holding, stocks: Mapping[str, Holding]) -> Holding:
    stock = stocks.get(_simplify(holding.name))
    return replace(holding, name=stock.name, id=stock.id) if stock else holding


def _simplify(name: str) -> str:
    """Name without differences in spelling, e.g. `apple` for Apple Inc."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = re.sub(r"\(.*?\)|[.'/]", "", text.lower()).replace("&", " and ")
    words = re.findall(r"[a-z0-9]+", text)
    if words[:1] == ["the"]:
        words = words[1:]
    while len(words) > 1 and words[-1] in COMPANY_ENDINGS:
        words.pop()
    return " ".join(words) or name  # e.g. a name in another script
