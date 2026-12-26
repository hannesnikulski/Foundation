"""Clickable bar charts of the countries, sectors and holdings of a portfolio."""

from collections.abc import Iterable, Mapping

import pandas as pd
import streamlit as st

from foundation.assets import AssetInfo
from foundation.portfolio.exposure import (
    CATCH_ALL,
    Dimension,
    combine,
    get_missing_share,
)
from foundation.ui.theme import get_chart_colors

ROW_HEIGHT = 26
PERCENT = "%.2f%%"
FADED = 0.35  # opacity of the other bars while a row is selected


def show_missing_data(infos: Iterable[AssetInfo], dimension: Dimension) -> None:
    """Names the assets that the chart lacks data for."""
    missing = [
        info.name if share == 1 else f"{info.name} ({share:.1%} of it)"
        for info in infos
        if (share := get_missing_share(info, dimension))
    ]
    if missing:
        st.caption(
            f":material/info: No {dimension} available for: {', '.join(missing)}"
        )


def show_distribution(
    contributions: pd.DataFrame,
    title: str,
    names: Mapping[str, str],
    limit: int | None = None,
) -> None:
    """The chart, and how much each asset adds to the clicked row."""
    data = combine(contributions).head(limit or len(contributions))
    selected = _show_chart(data, title)
    if selected is None:
        st.caption("Click a row to see how much each asset contributes.")
    else:
        _show_assets(contributions[contributions["ID"] == selected], names)


def _show_chart(data: pd.DataFrame, title: str) -> str | None:
    """Returns the ID of the clicked row, if any."""
    key = f"distribution_{title}"
    # Read before drawing the chart, because the selection changes its colors.
    selected = _get_selected_row(key, len(data))
    st.echarts_chart(
        _get_chart_options(_get_chart_data(data, selected)),
        height=ROW_HEIGHT * len(data) + 10,
        key=key,
        on_select="rerun",
        alt=f"{title}, led by {data['Name'].iloc[0]} with {data['Share'].iloc[0]:.1%}",
    )
    return None if selected is None else data["ID"].iloc[selected]


def _get_selected_row(key: str, count: int) -> int | None:
    if key not in st.session_state:
        return None
    groups = st.session_state[key].selection.selected
    rows = [row for group in groups for row in group["data_indices"]]
    # The portfolio may have changed since the click.
    return rows[0] if rows and rows[0] < count else None


def _get_chart_data(data: pd.DataFrame, selected: int | None) -> pd.DataFrame:
    """Each kind of bar has its own column, because it has its own color."""
    percentage = data["Share"] * 100
    is_catch_all = data["ID"].isin(CATCH_ALL)
    is_faded = (data.index != selected) & (selected is not None)
    is_ambiguous = data["Name"].duplicated(keep=False)
    return pd.DataFrame(
        {
            "Name": data["Name"].where(
                ~is_ambiguous, data["Name"] + " (" + data["ID"] + ")"
            ),
            "Percentage": percentage,
            "Listed": percentage.where(~is_catch_all & ~is_faded),
            "Not listed": percentage.where(is_catch_all & ~is_faded),
            "Listed, faded": percentage.where(~is_catch_all & is_faded),
            "Not listed, faded": percentage.where(is_catch_all & is_faded),
            # Leaves room for the value next to the longest bar.
            "Row": percentage.max() * 1.2,
        }
    )


def _get_chart_options(data: pd.DataFrame) -> dict:
    colors = get_chart_colors()

    def get_bars(column: str, color: str, opacity: float = 1) -> dict:
        return {
            "type": "bar",
            "encode": {"x": column, "y": "Name"},
            "barWidth": 16,
            "barGap": "-100%",
            "silent": True,
            "itemStyle": {"color": color, "opacity": opacity},
            "label": {
                "show": True,
                "position": "right",
                "formatter": PERCENT,
                "color": colors.ink,
                "opacity": 1,  # stays readable while the bar is faded
            },
        }

    # Invisible bars across the whole row, so that small bars are easy to click.
    click_area = {
        "type": "bar",
        "encode": {"x": "Row", "y": "Name", "tooltip": ["Percentage"]},
        # Its own axis, because bars of different widths on one axis are not centered.
        "yAxisIndex": 1,
        "barWidth": ROW_HEIGHT,
        "z": 3,
        "itemStyle": {"color": "transparent"},
        "emphasis": {"itemStyle": {"color": colors.selection}},
        "selectedMode": "single",
        "select": {"itemStyle": {"color": colors.selection, "borderWidth": 0}},
    }
    return {
        "dataset": {"source": data},
        "grid": {"left": 0, "right": 0, "top": 0, "bottom": 0, "containLabel": True},
        "tooltip": {"valueFormatter": PERCENT},
        "xAxis": {"type": "value", "show": False, "max": data["Row"].iloc[0]},
        "yAxis": [
            {
                "type": "category",
                "inverse": True,
                "axisLine": {"show": False},
                "axisTick": {"show": False},
                "axisLabel": {
                    "interval": 0,
                    "width": 200,
                    "overflow": "truncate",
                    "color": colors.ink,
                },
            },
            {
                "type": "category",
                "inverse": True,
                "show": False,
                "axisLabel": {"show": False},  # otherwise it still takes up space
            },
        ],
        "series": [
            get_bars("Listed", colors.primary),
            get_bars("Not listed", colors.muted),
            get_bars("Listed, faded", colors.primary, FADED),
            get_bars("Not listed, faded", colors.muted, FADED),
            click_area,
        ],
    }


def _show_assets(contributions: pd.DataFrame, names: Mapping[str, str]) -> None:
    """How much each asset adds to one country, sector or holding."""
    parts = contributions.sort_values("Contribution", ascending=False)
    name, total = parts["Name"].iloc[0], parts["Contribution"].sum()
    st.markdown(f"**{name}: {total:.2%} of the portfolio**")
    table = pd.DataFrame(
        {
            "Contribution": parts["Contribution"],
            "Asset weight": parts["Weight"],
            "Share in asset": parts["Share"],
        }
    )
    # A static table wraps long names, so all columns fit next to each other.
    st.table(
        table.map("{:.2%}".format).set_index(parts["Asset"].map(names).rename("Asset")),
        alt=f"Contribution of each asset to {name}",
    )
    st.caption(
        "Contribution = asset weight × share in asset. Click the row again to clear."
    )
