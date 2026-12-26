import pandas as pd
import streamlit as st

from foundation.optimization import Problem
from foundation.optimization.frontier import get_efficient_frontier
from foundation.optimization.returns import MONTHS_PER_YEAR, to_monthly_returns
from foundation.ui.data import load_histories, load_infos
from foundation.ui.frontier_chart import CURRENT, show_frontier_chart
from foundation.ui.limits_form import select_limits, show_unreachable
from foundation.ui.model_form import select_models
from foundation.ui.optimization_results import optimize, show_key_figures, show_weights
from foundation.ui.state import get_holdings, set_optimized

PERIODS = {"3 years": 3, "5 years": 5, "10 years": 10, "Maximum": None}
DEFAULT_PERIOD = "5 years"
MIN_MONTHS = 12  # fewer months say nothing about risk or return
FEW_MONTHS = 36

weights = get_holdings().weights
if len(weights) < 2:
    st.info("Enter a portfolio with at least two assets on the Portfolio page first.")
    st.stop()

infos = load_infos(weights)
names = {asset: info.name for asset, info in infos.items()}

# Inputs
left, right = st.columns(2, gap="large")
with left:
    st.session_state.setdefault("period", DEFAULT_PERIOD)
    period = st.segmented_control(
        "Period", list(PERIODS), key="period", required=True, persist_state="session"
    )
with right:
    st.session_state.setdefault("risk_free", 2.0)
    risk_free = st.number_input(
        "Risk-free rate per year (%)",
        step=0.25,
        key="risk_free",
        persist_state="session",
        help="What you would earn without risk. Used for the Sharpe ratio.",
    )
models = select_models()
limits = select_limits(infos, weights)

# Returns
quotes = {asset: history.quotes for asset, history in load_histories(weights).items()}
years = PERIODS[period or DEFAULT_PERIOD]
returns = to_monthly_returns(quotes, years)
months = len(returns)
youngest = names[max(quotes, key=lambda asset: quotes[asset].index[0])]
if months < MIN_MONTHS:
    set_optimized({})
    st.warning(
        f"The assets only have {months} complete months in common, but at least "
        f"{MIN_MONTHS} are needed. The youngest asset is {youngest}."
    )
    st.stop()
st.caption(
    f"Based on {months} monthly returns in EUR with dividends reinvested, "
    f"{returns.index[0]:%b %Y} to {returns.index[-1]:%b %Y}. Past returns are a weak "
    "guide to future ones, so treat the optimised weights as a rough orientation."
)
if years and months < years * MONTHS_PER_YEAR:
    st.info(f"The period is shorter than selected because of {youngest}.")
if months < FEW_MONTHS:
    st.warning(f"{months} months are very little data for reliable estimates.")

# Optimisation
problem = Problem(returns, risk_free / 100, limits)
if problem.is_feasible:
    optimized = optimize(models, problem)
else:
    show_unreachable(limits, problem.assets)
    optimized = {}
set_optimized({name: p.weights.to_dict() for name, p in optimized.items()})
portfolios = {CURRENT: problem.evaluate(pd.Series(weights))} | optimized

# Results
st.subheader("Efficient frontier")
show_frontier_chart(
    problem,
    frontier=get_efficient_frontier(problem.without_limits()),
    limited_frontier=get_efficient_frontier(problem) if limits else [],
    portfolios=portfolios,
    infos=infos,
)
st.caption(
    "The efficient frontier shows the lowest possible risk for each expected return. "
    "Your limits apply to the optimised portfolios, but not to the current portfolio "
    "and the individual assets. Zoom with Ctrl + mouse wheel or the buttons at the "
    "top right, and drag to move."
)
show_key_figures(portfolios, problem.risk_free)
show_weights(portfolios, names)
