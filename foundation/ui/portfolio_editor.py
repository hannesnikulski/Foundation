"""Inputs for the assets of the portfolio and how much of each is held.

The holdings in the session state are the only source of truth. The widgets show
them, and write changes back in their callbacks.
"""

from collections.abc import Mapping

import streamlit as st

from foundation.assets import AssetSummary
from foundation.data.service import AssetDataError
from foundation.portfolio.holdings import Holdings, Unit
from foundation.ui.data import add_asset, search_assets
from foundation.ui.state import get_holdings, set_holdings

UNIT_LABELS = {Unit.PERCENT: "Percent", Unit.AMOUNT: "Amount (€)"}

ASSETS = "selected_assets"
UNIT = "selected_unit"
SEARCH = "asset_search"


def show_asset_selection(catalog: Mapping[str, AssetSummary]) -> None:
    holdings = get_holdings()
    st.session_state[ASSETS] = list(holdings.values)
    st.multiselect(
        "Assets",
        # Selected assets must be an option, even if the catalog can't be loaded.
        list(dict.fromkeys([*catalog, *holdings.values])),
        key=ASSETS,
        format_func=lambda asset: _get_label(asset, catalog),
        placeholder="Search ETFs by name or ISIN",
        wrap=True,
        on_change=lambda: set_holdings(
            get_holdings().with_assets(st.session_state[ASSETS])
        ),
    )


def show_stock_search() -> None:
    query = st.text_input(
        "Add a stock",
        type="search",
        key=SEARCH,
        placeholder="Name, symbol or ISIN",
        help="Searches Yahoo Finance when you press Enter. Many companies are listed "
        "on several exchanges. The prices are converted to EUR.",
    ).strip()
    if not query:
        return
    try:
        matches = search_assets(query)
    except AssetDataError as error:
        st.error(str(error), title="The search failed")
        return
    if not matches:
        st.info(f"No stocks found for “{query}”.")
    for asset in matches:
        st.button(
            f"{asset.name} ({asset.id}, {asset.exchange})",
            key=f"add_{asset.id}",
            icon=":material/add:",
            type="tertiary",
            on_click=_add_stock,
            args=(asset,),
        )


def show_values(catalog: Mapping[str, AssetSummary]) -> None:
    """One input per asset, and the total."""
    holdings = get_holdings()
    with st.container(horizontal=True, vertical_alignment="bottom"):
        _show_unit(holdings)
        st.button(
            "Equal weights",
            icon=":material/balance:",
            on_click=lambda: set_holdings(get_holdings().with_equal_weights()),
        )
    for asset in holdings.values:
        _show_value(asset, holdings, _get_label(asset, catalog))
    _show_total(holdings)


def _get_label(asset: str, catalog: Mapping[str, AssetSummary]) -> str:
    return f"{catalog[asset].name} ({asset})" if asset in catalog else asset


def _add_stock(asset: AssetSummary) -> None:
    try:
        add_asset(asset)
    except AssetDataError as error:
        st.error(str(error), title=f"Could not add {asset.name}")
        return
    holdings = get_holdings()
    if asset.id not in holdings.values:
        set_holdings(holdings.with_assets([*holdings.values, asset.id]))
    st.session_state[SEARCH] = ""


def _show_unit(holdings: Holdings) -> None:
    st.session_state[UNIT] = holdings.unit
    st.segmented_control(
        "Enter holdings as",
        list(Unit),
        key=UNIT,
        required=True,
        format_func=lambda unit: UNIT_LABELS[Unit(unit)],
        on_change=lambda: set_holdings(
            get_holdings().converted_to(Unit(st.session_state[UNIT]))
        ),
        help="With amounts, the percentages are calculated for you.",
    )


def _show_value(asset: str, holdings: Holdings, label: str) -> None:
    is_percent = holdings.unit == Unit.PERCENT
    key = f"value_{holdings.unit}_{asset}"
    st.session_state[key] = holdings.values[asset]
    st.number_input(
        f"{label} in {'%' if is_percent else '€'}",
        min_value=0.0,
        max_value=100.0 if is_percent else None,
        step=5.0 if is_percent else 100.0,
        key=key,
        on_change=_save_value,
        args=(asset, key),
    )
    if not is_percent:
        st.caption(f"{holdings.weights.get(asset, 0):.2%} of the portfolio")


def _save_value(asset: str, key: str) -> None:
    set_holdings(get_holdings().with_value(asset, st.session_state[key]))


def _show_total(holdings: Holdings) -> None:
    if holdings.unit == Unit.AMOUNT:
        st.metric("Total", f"{holdings.total:,.2f} €")
        return
    st.metric("Total", f"{holdings.total:.2f}%")
    if holdings.total > 0 and abs(holdings.total - 100) > 0.01:
        st.warning("The weights don't add up to 100%, so they are scaled to 100%.")
