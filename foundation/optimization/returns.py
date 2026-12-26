from collections.abc import Mapping

import pandas as pd

MONTHS_PER_YEAR = 12


def to_monthly_returns(
    quotes: Mapping[str, pd.Series], years: int | None = None
) -> pd.DataFrame:
    """Monthly returns per asset for the period that all assets have in common.

    `quotes` are daily. Only complete months count, and at most the last `years`.
    """
    common = pd.DataFrame(
        {asset: _get_returns(daily) for asset, daily in quotes.items()}
    ).dropna()
    return common.tail(years * MONTHS_PER_YEAR) if years else common


def _get_returns(daily: pd.Series) -> pd.Series:
    month_ends = daily.resample("ME").last()
    return month_ends[month_ends.index <= daily.index[-1]].pct_change()
