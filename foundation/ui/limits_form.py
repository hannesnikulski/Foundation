"""Inputs for the minimum and maximum share of countries, sectors and assets."""

from collections.abc import Mapping, Sequence

import pandas as pd
import streamlit as st

from foundation.assets import AssetInfo
from foundation.optimization import LinearLimit
from foundation.portfolio.exposure import (
    CATCH_ALL,
    OTHER,
    Dimension,
    combine,
    get_asset_exposures,
    get_contributions,
    get_exposures,
)


def select_limits(
    infos: Mapping[str, AssetInfo], weights: Mapping[str, float]
) -> tuple[LinearLimit, ...]:
    groups = {
        "countries": get_exposures(infos.values(), Dimension.COUNTRIES),
        "sectors": get_exposures(infos.values(), Dimension.SECTORS),
        "assets": get_asset_exposures(infos.values()),
    }
    limits = []
    for column, (group, exposures) in zip(st.columns(len(groups)), groups.items()):
        with column:
            limits += _select_group(group, exposures, weights)
    return tuple(limits)


def show_unreachable(limits: Sequence[LinearLimit], assets: pd.Index) -> None:
    """Explains why no portfolio of these assets meets the limits."""
    reasons = []
    for limit in limits:
        if not limit.is_reachable(assets):
            lowest, highest = limit.get_reachable(assets)
            reasons.append(
                f"- {limit.name} can only be between {lowest:.2%} and {highest:.2%}."
            )
    st.error(
        "\n".join(reasons)
        or "Each limit is possible on its own, but not all of them together.",
        title="No portfolio of these assets meets the limits",
    )


def _select_group(
    group: str, exposures: pd.DataFrame, weights: Mapping[str, float]
) -> list[LinearLimit]:
    names = _get_options(exposures, weights)
    selected = st.multiselect(
        f"Limit {group}",
        list(names),
        key=f"limited_{group}",
        format_func=lambda option: names.get(option, option),
        persist_state="session",
        placeholder="No limits",
        help="The optimised portfolios stay between the minimum and maximum share.",
    )
    limits = [
        _select_range(names[option], f"limit_{group}_{option}", shares)
        for option, shares in _get_shares(exposures, selected).items()
    ]
    if limits and exposures["ID"].isin(CATCH_ALL).any():
        st.caption(
            f"What the data source lists as “{OTHER}” or has no data for counts "
            "towards no limit, so the actual shares can be higher."
        )
    return limits


def _get_options(
    exposures: pd.DataFrame, weights: Mapping[str, float]
) -> dict[str, str]:
    """Names by ID. Largest share of the current portfolio first."""
    current = combine(get_contributions(exposures, weights))
    # Assets with a weight of 0 can add countries that the portfolio lacks.
    options = pd.concat([current, exposures]).drop_duplicates("ID")
    options = options[~options["ID"].isin(CATCH_ALL)]
    return dict(zip(options["ID"], options["Name"]))


def _get_shares(
    exposures: pd.DataFrame, selected: Sequence[str]
) -> dict[str, pd.Series]:
    """The share in each asset, by selected ID."""
    return {
        option: exposures[exposures["ID"] == option].set_index("Asset")["Share"]
        for option in selected
    }


def _select_range(name: str, key: str, shares: pd.Series) -> LinearLimit:
    minimum, maximum = st.slider(
        f"Share of {name}",
        min_value=0,
        max_value=100,
        value=(0, 100),
        format="%d%%",
        key=key,
        persist_state="session",
    )
    return LinearLimit(name, shares, minimum / 100, maximum / 100)
