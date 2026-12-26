"""Chart colors for the active theme."""

from dataclasses import dataclass

import streamlit as st


@dataclass(frozen=True)
class ChartColors:
    primary: str
    secondary: str
    muted: str
    ink: str
    surface: str
    selection: str


LIGHT = ChartColors(
    primary="#257de0",
    secondary="#f47230",
    muted="#a3a3a3",
    ink="#191919",
    surface="#ffffff",
    selection="rgba(37, 125, 224, 0.15)",
)
DARK = ChartColors(
    primary="#338ced",
    secondary="#e76624",
    muted="#7a7a7a",
    ink="#efefef",
    surface="#191919",
    selection="rgba(51, 140, 237, 0.25)",
)


def get_chart_colors() -> ChartColors:
    return DARK if st.context.theme.type == "dark" else LIGHT
