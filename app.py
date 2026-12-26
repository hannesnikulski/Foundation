"""Portfolio analysis: run with `uv run streamlit run app.py`."""

import streamlit as st

st.set_page_config(layout="wide")

page = st.navigation(
    [
        st.Page(
            "app_pages/portfolio.py",
            title="Portfolio",
            icon=":material/account_balance_wallet:",
            help="Select assets and enter how much of each you hold. Export the "
            "portfolio, or import a saved one.",
        ),
        st.Page(
            "app_pages/overview.py",
            title="Overview",
            icon=":material/donut_small:",
            help="Countries, sectors and largest holdings of your portfolio or of an "
            "optimised one.",
        ),
        st.Page(
            "app_pages/optimization.py",
            title="Optimization",
            icon=":material/query_stats:",
            help="Efficient frontier and optimised portfolios, with limits for "
            "countries, sectors and assets.",
        ),
    ],
    position="top",
)
st.title(page.title)
page.run()
