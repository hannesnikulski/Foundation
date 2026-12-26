import streamlit as st

from foundation.ui.data import load_catalog, refresh_assets
from foundation.ui.portfolio_editor import (
    show_asset_selection,
    show_stock_search,
    show_values,
)
from foundation.ui.portfolio_transfer import show_export, show_import
from foundation.ui.state import get_holdings

catalog = load_catalog()
editor, tools = st.columns([2, 1], gap="large")

with editor:
    show_asset_selection(catalog)
    show_stock_search()
    if get_holdings().values:
        show_values(catalog)
    else:
        st.info("Select an asset, add a stock or import a portfolio to start.")

with tools:
    st.subheader("Save and load")
    show_export(catalog)
    show_import()

    st.subheader("Data")
    if st.button(
        "Refresh data",
        icon=":material/refresh:",
        disabled=not get_holdings().values,
        help="Prices are updated daily and asset information monthly. This fetches "
        "both for the assets of the portfolio now.",
    ):
        with st.spinner("Fetching data…"):
            errors = refresh_assets(get_holdings().values)
        for asset, error in errors.items():
            st.error(error, title=f"Could not update {asset}")
        if not errors:
            st.success("The data is up to date.")
