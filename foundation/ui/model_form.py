"""Selection of the optimisation models and their parameters."""

import dataclasses
from collections.abc import Callable, Mapping
from typing import Any, get_type_hints

import streamlit as st

import models
from foundation.optimization import Model
from foundation.optimization.builtin import MaximumSharpe, MinimumVariance
from foundation.optimization.discovery import discover_models

DEFAULT_MODELS = [MinimumVariance.get_name(), MaximumSharpe.get_name()]
SELECTED = "selected_models"

type Input = Callable[[str, Any, str], Any]  # from label, default and key


def _number_input(label: str, default: Any, key: str) -> Any:
    st.session_state.setdefault(key, default)
    return st.number_input(label, key=key, persist_state="session")


def _checkbox(label: str, default: Any, key: str) -> Any:
    st.session_state.setdefault(key, default)
    return st.checkbox(label, key=key, persist_state="session")


def _text_input(label: str, default: Any, key: str) -> Any:
    st.session_state.setdefault(key, default)
    return st.text_input(label, key=key, persist_state="session")


INPUTS: dict[type, Input] = {
    int: _number_input,
    float: _number_input,
    bool: _checkbox,
    str: _text_input,
}


def select_models() -> dict[str, Model]:
    """The chosen models by name, built-in and custom."""
    found = discover_models(models)
    for source, error in found.errors.items():
        st.error(error, title=f"Could not load the model {source}")
    st.session_state.setdefault(SELECTED, DEFAULT_MODELS)
    names = st.multiselect(
        "Models",
        list(found.models),
        key=SELECTED,
        persist_state="session",
        placeholder="Select a model",
        help="Add your own models as Python files in the folder `models`.",
    )
    selected = {name: found.models[name] for name in names}
    _show_descriptions(selected)
    return _configure(selected)


def _show_descriptions(selected: Mapping[str, type[Model]]) -> None:
    st.caption(
        "\n".join(
            f"- **{name}:** {model.get_description()}"
            for name, model in selected.items()
        )
    )


def _configure(selected: Mapping[str, type[Model]]) -> dict[str, Model]:
    configured = {}
    for name, model in selected.items():
        if fields := _get_inputs(model):
            with st.expander(f"{name} parameters", icon=":material/tune:"):
                values = {
                    field.name: show(
                        field.name.replace("_", " ").capitalize(),
                        field.default,
                        f"parameter_{name}_{field.name}",
                    )
                    for field, show in fields
                }
        else:
            values = {}
        configured[name] = model(**values)
    return configured


def _get_inputs(model: type[Model]) -> list[tuple[dataclasses.Field, Input]]:
    """Parameters that have a default value and a type with an input."""
    types = get_type_hints(model)
    return [
        (field, INPUTS[types[field.name]])
        for field in dataclasses.fields(model)
        if types[field.name] in INPUTS and field.default is not dataclasses.MISSING
    ]
