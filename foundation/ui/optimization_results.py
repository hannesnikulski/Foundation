"""Runs the models, and shows their portfolios next to each other."""

from collections.abc import Mapping

import pandas as pd
import streamlit as st

from foundation.optimization import Model, Portfolio, Problem

ACTIVE_WEIGHT = 0.005  # assets above this weight count as active


def optimize(models: Mapping[str, Model], problem: Problem) -> dict[str, Portfolio]:
    """The portfolio of each model that has a solution."""
    portfolios = {}
    for name, model in models.items():
        try:
            portfolio = model.optimize(problem)
        except Exception as error:  # noqa: BLE001, custom models can fail in any way
            st.error(f"{type(error).__name__}: {error}", title=f"{name} failed")
            continue
        if portfolio:
            portfolios[name] = portfolio
        else:
            st.info(_explain_missing(name, problem))
    return portfolios


def show_key_figures(portfolios: Mapping[str, Portfolio], risk_free: float) -> None:
    st.subheader("Key figures")
    st.table(
        pd.DataFrame(
            {
                name: {
                    "Expected return": f"{portfolio.expected_return:.2%}",
                    "Volatility": f"{portfolio.volatility:.2%}",
                    "Variance": f"{portfolio.variance:.5f}",
                    "Sharpe ratio": f"{portfolio.sharpe(risk_free):.2f}",
                    "Active assets": _count_active(portfolio),
                }
                for name, portfolio in portfolios.items()
            }
        ),
        alt="Risk and return of the portfolios",
    )
    st.caption(
        "Risk and return are per year. Active assets have a weight of more than "
        f"{ACTIVE_WEIGHT:.1%}."
    )


def show_weights(portfolios: Mapping[str, Portfolio], names: Mapping[str, str]) -> None:
    st.subheader("Weights")
    table = pd.DataFrame({name: p.weights for name, p in portfolios.items()})
    st.table(
        table.map(_format_weight).rename(index=names),
        alt="Weight of each asset in the portfolios",
    )
    st.caption(f"Active assets, with more than {ACTIVE_WEIGHT:.1%}, are bold.")


def _format_weight(weight: float) -> str:
    """Markdown that emphasises active assets."""
    text = f"{weight:.2%}"
    return f"**{text}**" if weight > ACTIVE_WEIGHT else f":gray[{text}]"


def _count_active(portfolio: Portfolio) -> str:
    active = (portfolio.weights > ACTIVE_WEIGHT).sum()
    return f"{active} of {len(portfolio.weights)}"


def _explain_missing(name: str, problem: Problem) -> str:
    best = problem.highest_return
    if best and best.expected_return <= problem.risk_free:
        return (
            f"{name} has no solution: no possible portfolio returned more than the "
            "risk-free rate."
        )
    return f"{name} has no solution."
