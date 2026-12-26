"""What the pages share during a session."""

from collections.abc import Iterable, Mapping

import streamlit as st

from foundation.portfolio.holdings import Holdings

HOLDINGS = "holdings"
OPTIMIZED = "optimized_weights"

type Weights = dict[str, float]


def get_holdings() -> Holdings:
    return st.session_state.setdefault(HOLDINGS, Holdings())


def set_holdings(holdings: Holdings) -> None:
    st.session_state[HOLDINGS] = holdings


def set_optimized(portfolios: Mapping[str, Weights]) -> None:
    st.session_state[OPTIMIZED] = dict(portfolios)


def get_optimized(assets: Iterable[str]) -> dict[str, Weights]:
    """The last optimised portfolios, unless they are for other assets."""
    portfolios: dict[str, Weights] = st.session_state.get(OPTIMIZED, {})
    return {
        name: weights
        for name, weights in portfolios.items()
        if weights.keys() == set(assets)
    }
