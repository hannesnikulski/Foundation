"""Risk and return of the efficient frontiers, the assets and the portfolios."""

from collections.abc import Iterable, Iterator, Mapping
from itertools import cycle

import numpy as np
import pandas as pd
import streamlit as st

from foundation.assets import AssetInfo
from foundation.optimization import Portfolio, Problem
from foundation.ui.theme import ChartColors, get_chart_colors

CURRENT = "Current"
ASSETS = "Assets"
FRONTIER = "Efficient frontier"
LIMITED_FRONTIER = "Efficient frontier with limits"

VOLATILITY = "Volatility"
RETURN = "Expected return"
# Portfolios differ by shape and label, so any number of models can be told apart.
SHAPES = ["rect", "diamond", "triangle", "roundRect", "pin", "arrow"]


def show_frontier_chart(
    problem: Problem,
    frontier: Iterable[Portfolio],
    limited_frontier: Iterable[Portfolio],
    portfolios: Mapping[str, Portfolio],
    infos: Mapping[str, AssetInfo],
) -> None:
    """Assets are labeled with their ticker, the tooltip contains their full name."""
    data = pd.DataFrame(
        [
            *(_to_row(FRONTIER, p) for p in frontier),
            *(_to_row(LIMITED_FRONTIER, p) for p in limited_frontier),
            *_get_asset_rows(problem, infos),
            *(_to_row(name, p) for name, p in portfolios.items()),
        ]
    )
    st.echarts_chart(
        _get_options(data, get_chart_colors()),
        height=520,
        key="frontier_chart",
        alt="Risk and return of the efficient frontier, the assets and the portfolios. "
        "The key figures below contain the values.",
    )


def _get_asset_rows(problem: Problem, infos: Mapping[str, AssetInfo]) -> Iterator[dict]:
    """Each asset as a portfolio that contains nothing else."""
    for asset, weights in zip(problem.assets, np.eye(len(problem.assets))):
        info = infos[asset]
        yield _to_row(
            ASSETS, problem.evaluate(weights), info.name, info.ticker or info.id
        )


def _to_row(
    series: str, portfolio: Portfolio, name: str | None = None, label: str | None = None
) -> dict:
    return {
        "Series": series,
        "Name": name or series,
        "Label": label or series,
        VOLATILITY: portfolio.volatility * 100,
        RETURN: portfolio.expected_return * 100,
    }


def _get_options(data: pd.DataFrame, colors: ChartColors) -> dict:
    names = list(data["Series"].unique())
    shapes = cycle(SHAPES)
    series = []
    for index, name in enumerate(names):
        if name == FRONTIER:
            style = _get_line(colors.muted)
        elif name == LIMITED_FRONTIER:
            style = _get_line(colors.primary)
        elif name == ASSETS:
            style = _get_points("emptyCircle", 9, colors.muted, colors)
        elif name == CURRENT:
            style = _get_points("circle", 14, colors.secondary, colors)
        else:
            style = _get_points(next(shapes), 14, colors.primary, colors, "left")
        encode = {
            "x": VOLATILITY,
            "y": RETURN,
            "itemName": "Name",
            "tooltip": [RETURN, VOLATILITY],
        }
        # Dataset 0 is the whole table, the others are filtered by series.
        series.append(
            style | {"name": name, "datasetIndex": index + 1, "encode": encode}
        )
    return {
        "dataset": [{"source": data}, *(_filter_series(name) for name in names)],
        "legend": {"top": 0, "data": names},
        "tooltip": {"trigger": "item", "valueFormatter": "%.2f%%"},
        "grid": {"top": 70, "left": 50, "right": 90, "bottom": 40},
        # The space on the left is for the labels of the portfolios.
        "xAxis": _get_axis("Volatility per year (risk)", 28)
        | {"boundaryGap": ["15%", "5%"]},
        "yAxis": _get_axis("Expected return per year", 45),
        "series": series,
        "dataZoom": [_get_zoom("xAxisIndex"), _get_zoom("yAxisIndex")],
        "toolbox": _get_zoom_buttons(colors),
    }


def _filter_series(name: str) -> dict:
    return {
        "transform": {"type": "filter", "config": {"dimension": "Series", "=": name}}
    }


def _get_axis(title: str, gap: int) -> dict:
    return {
        "type": "value",
        "name": title,
        "nameLocation": "middle",
        "nameGap": gap,
        "scale": True,
        "axisLabel": {"formatter": "%.1f%%", "hideOverlap": True},
    }


def _get_zoom(axis: str) -> dict:
    """Zoom with the mouse wheel, and move by dragging."""
    return {
        "type": "inside",
        axis: 0,
        "zoomOnMouseWheel": "ctrl",  # without Ctrl, the wheel scrolls the page
        "filterMode": "none",  # keeps lines whose points are partly out of view
        "minValueSpan": 1,  # smaller steps would need more decimals on the axis
    }


def _get_zoom_buttons(colors: ChartColors) -> dict:
    return {
        "top": 30,
        "right": 0,
        "iconStyle": {"borderColor": colors.ink},
        "feature": {
            "dataZoom": {
                "filterMode": "none",
                "title": {"zoom": "Zoom into an area", "back": "Undo zoom"},
            },
            "restore": {"title": "Reset zoom"},
        },
    }


def _get_line(color: str) -> dict:
    return {
        "type": "line",
        "showSymbol": False,
        "symbolSize": 10,
        "lineStyle": {"width": 2, "color": color},
        "itemStyle": {"color": color},
    }


def _get_points(
    symbol: str, size: int, color: str, colors: ChartColors, label: str = "right"
) -> dict:
    is_filled = not symbol.startswith("empty")
    return {
        "type": "scatter",
        "symbol": symbol,
        "symbolSize": size,
        "z": 4 if is_filled else 3,
        "itemStyle": {"color": color, "opacity": 1}
        | ({"borderColor": colors.surface, "borderWidth": 2} if is_filled else {}),
        "label": {
            "show": True,
            "position": label,
            "formatter": "{@Label}",
            "color": colors.ink,
        },
        "labelLayout": {"hideOverlap": True},  # the legend and tooltip remain
    }
