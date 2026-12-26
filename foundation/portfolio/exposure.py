"""How much of a portfolio is invested in each country, sector and company."""

from collections.abc import Iterable, Mapping
from enum import StrEnum

import pandas as pd

from foundation.assets import AssetInfo, Holding, Part

OTHER = "Other"  # justETF's name for everything that it doesn't list
NO_DATA = "No data"
CATCH_ALL = (OTHER, NO_DATA)
ROUNDING = 0.001  # shares are rounded, so smaller gaps are not missing data


class Dimension(StrEnum):
    """The values are the names of the fields in `AssetInfo`."""

    COUNTRIES = "countries"
    SECTORS = "sectors"
    HOLDINGS = "holdings"


def get_exposures(infos: Iterable[AssetInfo], dimension: Dimension) -> pd.DataFrame:
    """The parts of each asset, one row per asset and part.

    `ID` identifies a part across assets, `Share` is its fraction of the asset.
    """
    rows = [
        (info.id, _get_id(part), part.name, part.share)
        for info in infos
        for part in _get_parts(info, dimension)
    ]
    table = pd.DataFrame(rows, columns=["Asset", "ID", "Name", "Share"])
    # An ETF can list a company twice, e.g. two classes of shares.
    return table.groupby(["Asset", "ID"], as_index=False, sort=False).agg(
        {"Name": "first", "Share": "sum"}
    )


def get_asset_exposures(infos: Iterable[AssetInfo]) -> pd.DataFrame:
    """Like `get_exposures`, but every asset only consists of itself."""
    rows = [(info.id, info.id, f"{info.name} ({info.id})", 1.0) for info in infos]
    return pd.DataFrame(rows, columns=["Asset", "ID", "Name", "Share"])


def get_missing_share(info: AssetInfo, dimension: Dimension) -> float:
    """The fraction of the asset that there is no data for."""
    parts = getattr(info, dimension.value)
    if dimension == Dimension.HOLDINGS:  # only the largest ones are ever listed
        return 0.0 if parts else 1.0
    missing = 1 - sum(part.share for part in parts)
    return missing if missing > ROUNDING else 0.0


def get_contributions(
    exposures: pd.DataFrame, weights: Mapping[str, float]
) -> pd.DataFrame:
    """Adds the `Weight` of the asset and its `Contribution` to the portfolio."""
    table = exposures.assign(Weight=exposures["Asset"].map(weights).fillna(0.0))
    table["Contribution"] = table["Weight"] * table["Share"]
    return table[table["Weight"] > 0]


def combine(contributions: pd.DataFrame) -> pd.DataFrame:
    """Portfolio share per part: largest first, catch-all groups last."""
    totals = contributions.groupby("ID", as_index=False).agg(
        {"Name": "first", "Contribution": "sum"}
    )
    rank = totals["ID"].map({OTHER: 1, NO_DATA: 2}).fillna(0)
    return (
        totals.rename(columns={"Contribution": "Share"})
        .assign(rank=rank)
        .sort_values(["rank", "Share"], ascending=[True, False])
        .drop(columns="rank")
        .reset_index(drop=True)
    )


def _get_parts(info: AssetInfo, dimension: Dimension) -> tuple[Part, ...]:
    parts = getattr(info, dimension.value)
    missing = get_missing_share(info, dimension)
    if dimension == Dimension.HOLDINGS or not missing:
        return parts
    return (*parts, Part(NO_DATA, missing))


def _get_id(part: Part) -> str:
    return (part.id if isinstance(part, Holding) else None) or part.name
