"""Export and import of the portfolio."""

from collections.abc import Mapping
from dataclasses import replace

import streamlit as st

from foundation.assets import AssetSummary
from foundation.data.service import AssetDataError
from foundation.portfolio.file import (
    PortfolioFileError,
    read_portfolio,
    write_portfolio,
)
from foundation.portfolio.holdings import Holdings
from foundation.ui.data import add_asset, get_service
from foundation.ui.state import get_holdings, set_holdings

IMPORTS = "import_count"


def show_export(catalog: Mapping[str, AssetSummary]) -> None:
    holdings = get_holdings()
    names = {
        asset: catalog[asset].name for asset in holdings.values if asset in catalog
    }
    st.download_button(
        "Export portfolio",
        data=write_portfolio(holdings, names),
        file_name="portfolio.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
        disabled=not holdings.values,
    )


def show_import() -> None:
    # A new key empties the uploader, so that the same file can be imported again.
    key = f"import_{st.session_state.setdefault(IMPORTS, 0)}"
    st.file_uploader(
        "Import portfolio",
        type="csv",
        key=key,
        on_change=_import_portfolio,
        args=(key,),
        help="A CSV file with the columns ID, and Weight (in percent) or Amount (in "
        "EUR). The ID is the ISIN of an ETF, or the Yahoo symbol or ISIN of a stock. "
        "It replaces the current portfolio.",
    )


def _import_portfolio(key: str) -> None:
    """Keeps the current portfolio if the file is invalid."""
    file = st.session_state[key]
    if file is None:
        return
    st.session_state[IMPORTS] += 1
    try:
        holdings, unknown = _resolve_assets(read_portfolio(file.getvalue()))
    except (PortfolioFileError, AssetDataError) as error:
        st.error(str(error), title=f"Could not import {file.name}")
        return
    if unknown:
        st.warning(f"Not found and therefore left out: {', '.join(unknown)}.")
    set_holdings(holdings)
    st.toast(f"Imported {file.name}")


def _resolve_assets(holdings: Holdings) -> tuple[Holdings, list[str]]:
    """Replaces ISINs of stocks by their ID. Also returns what was not found."""
    values: dict[str, float] = {}
    unknown = []
    for identifier, value in holdings.values.items():
        asset = get_service().find(identifier)
        if asset is None:
            unknown.append(identifier)
            continue
        if asset.id in values:  # e.g. once by symbol and once by ISIN
            raise PortfolioFileError(f"{asset.id} is listed more than once.")
        add_asset(asset)
        values[asset.id] = value
    if not values:
        raise PortfolioFileError("None of these assets were found.")
    return replace(holdings, values=values), unknown
