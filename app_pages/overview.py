import streamlit as st

from foundation.portfolio.companies import merge_companies
from foundation.portfolio.exposure import (
    Dimension,
    combine,
    get_contributions,
    get_exposures,
)
from foundation.ui.data import load_infos
from foundation.ui.distribution import show_distribution, show_missing_data
from foundation.ui.state import get_holdings, get_optimized

CURRENT = "Current"
TOP_HOLDINGS = 10

current = get_holdings().weights
if not current:
    st.info("Enter how much you hold on the Portfolio page first.")
    st.stop()

portfolios = {CURRENT: current} | get_optimized(current)
if len(portfolios) > 1:
    choice = st.segmented_control(
        "Portfolio", list(portfolios), default=CURRENT, required=True, key="portfolio"
    )
else:
    choice = CURRENT
    st.caption("Optimised portfolios appear here after a visit to Optimization.")
weights = portfolios[choice]

infos = merge_companies(load_infos(current))
names = {asset: info.name for asset, info in infos.items()}
held = [infos[asset] for asset, weight in weights.items() if weight > 0]
contributions = {
    dimension: get_contributions(get_exposures(infos.values(), dimension), weights)
    for dimension in Dimension
}

columns = st.columns(2, gap="large")
for column, dimension in zip(columns, (Dimension.COUNTRIES, Dimension.SECTORS)):
    with column:
        st.subheader(dimension.capitalize())
        show_missing_data(held, dimension)
        show_distribution(contributions[dimension], dimension.capitalize(), names)

st.subheader(f"Top {TOP_HOLDINGS} holdings")
show_missing_data(held, Dimension.HOLDINGS)
holdings = contributions[Dimension.HOLDINGS]
if holdings.empty:
    st.info("No holdings are available for this portfolio.")
    st.stop()
total = combine(holdings).head(TOP_HOLDINGS)["Share"].sum()
st.caption(
    f"Together {total:.2%} of the portfolio. The data source only lists the ten "
    "largest holdings of each ETF, so with several ETFs the actual shares can be "
    "higher."
)
show_distribution(holdings, "Holdings", names, limit=TOP_HOLDINGS)
