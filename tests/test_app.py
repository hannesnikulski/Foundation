"""Uses the whole app like a user would, with a fake provider."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from foundation.optimization.builtin import MaximumSharpe, MinimumVariance
from foundation.portfolio.holdings import Unit
from foundation.ui import data, distribution
from tests.conftest import EUROPE, STOCK, WORLD


@pytest.fixture
def app(tmp_path, monkeypatch, provider) -> AppTest:
    monkeypatch.setenv("FOUNDATION_DATABASE_URL", f"sqlite:///{tmp_path / 'app.db'}")
    monkeypatch.setattr(data, "PROVIDERS", (provider,))
    for cached in (data._load_catalog, data._load_info, data._load_history):
        cached.clear()
    data.search_assets.clear()
    app = AppTest.from_file("../app.py", default_timeout=20).run()
    assert not app.exception
    return app


def open_page(app: AppTest, name: str) -> AppTest:
    app.switch_page(f"app_pages/{name}.py").run()
    assert not app.exception
    return app


@pytest.fixture
def portfolio(app) -> AppTest:
    """Half World, half Europe."""
    app.multiselect[0].set_value([WORLD.id, EUROPE.id]).run()
    get_button(app, "Equal weights").click().run()
    assert not app.exception
    return app


def get_button(app: AppTest, label: str):
    return next(button for button in app.button if button.label == label)


def test_pages_explain_what_is_missing(app):
    for name in ("portfolio", "overview", "optimization"):
        assert open_page(app, name).info


def test_entering_weights_and_amounts(portfolio):
    assert [field.value for field in portfolio.number_input] == [50.0, 50.0]
    portfolio.segmented_control[0].set_value(Unit.AMOUNT).run()
    portfolio.number_input[0].set_value(300.0).run()
    assert portfolio.metric[0].value == "350.00 €"
    assert portfolio.caption[0].value == "85.71% of the portfolio"


def test_adding_a_stock(app):
    app.text_input[0].set_value("SAP").run()
    get_button(app, "SAP SE (SAP.DE, XETRA)").click().run()
    assert not app.exception
    assert app.multiselect[0].value == [STOCK.id]
    assert app.text_input[0].value == ""


def test_importing_a_portfolio(app):
    content = f"ID,Weight\n{WORLD.id},40\nDE0007164600,60\nMISSING,0\n".encode()
    app.file_uploader[0].upload("saved.csv", content).run()
    assert not app.exception
    assert app.multiselect[0].value == [WORLD.id, STOCK.id]
    assert "MISSING" in app.warning[0].value


def test_invalid_import_keeps_the_portfolio(portfolio):
    portfolio.file_uploader[0].upload("saved.csv", b"nonsense").run()
    assert portfolio.error
    assert portfolio.multiselect[0].value == [WORLD.id, EUROPE.id]


def test_portfolio_survives_changing_pages(portfolio):
    open_page(portfolio, "overview")
    open_page(portfolio, "portfolio")
    assert [field.value for field in portfolio.number_input] == [50.0, 50.0]


def test_limits_apply_and_optimised_portfolios_reach_the_overview(portfolio):
    open_page(portfolio, "optimization")
    assert len(get_series(portfolio)) == 5  # frontier, assets, current, 2 models

    portfolio.multiselect(key="limited_countries").set_value(["France"]).run()
    portfolio.slider[0].set_range(30, 40).run()
    assert not portfolio.exception
    assert "Efficient frontier" in get_series(portfolio)
    assert "Efficient frontier with limits" in get_series(portfolio)

    open_page(portfolio, "overview")
    portfolio.segmented_control(key="portfolio").set_value("Minimum variance").run()
    chart = portfolio.echarts_chart[0]
    table = chart.datasets[chart.spec["dataset"]["source"]["name"]]
    france = table.set_index("Name")["Percentage"]["France"]
    assert 30 - 1e-3 <= france <= 40 + 1e-3

    open_page(portfolio, "optimization")
    assert portfolio.slider[0].value == (30, 40)


def test_overview_names_assets_without_data(portfolio):
    open_page(portfolio, "overview")
    captions = [caption.value for caption in portfolio.caption]
    missing = [text for text in captions if text.startswith(":material/info:")]
    assert missing == [
        ":material/info: No sectors available for: Europe ETF (20.0% of it)",
        ":material/info: No holdings available for: Europe ETF",
    ]


def test_only_the_selected_row_keeps_its_color():
    data = pd.DataFrame(
        {
            "ID": ["A", "B", "Other"],
            "Name": ["A", "B", "Other"],
            "Share": [0.5, 0.3, 0.2],
        }
    )
    kinds = ["Listed", "Not listed", "Listed, faded", "Not listed, faded"]

    def get_kinds(selected: int | None) -> list[str]:
        return distribution._get_chart_data(data, selected)[kinds].idxmax(1).tolist()

    assert get_kinds(None) == ["Listed", "Listed", "Not listed"]
    assert get_kinds(1) == ["Listed, faded", "Listed", "Not listed, faded"]


def test_frontier_has_tickers_as_labels_and_full_names_in_the_tooltip(portfolio):
    open_page(portfolio, "optimization")
    chart = portfolio.echarts_chart[0]
    table = chart.datasets[chart.spec["dataset"][0]["source"]["name"]]
    assets = table[table["Series"] == "Assets"].set_index("Label")["Name"]
    assert assets.to_dict() == {"WRLD": "World ETF", "EURO": "Europe ETF"}


def test_selected_models_are_described(portfolio):
    open_page(portfolio, "optimization")
    descriptions = portfolio.caption[0].value
    for model in (MinimumVariance, MaximumSharpe):
        assert f"**{model.get_name()}:** {model.get_description()}" in descriptions


def test_active_weights_are_bold(app):
    app.multiselect[0].set_value([WORLD.id]).run()  # starts at 100 %
    app.multiselect[0].set_value([WORLD.id, EUROPE.id]).run()  # starts at 0 %
    open_page(app, "optimization")
    current = app.table[1].value["Current"]
    assert current.tolist() == ["**100.00%**", ":gray[0.00%]"]


def test_limiting_an_asset(portfolio):
    open_page(portfolio, "optimization")
    portfolio.multiselect(key="limited_assets").set_value([EUROPE.id]).run()
    portfolio.slider[0].set_range(0, 5).run()
    assert not portfolio.exception
    assert "Efficient frontier with limits" in get_series(portfolio)
    for weights in portfolio.session_state["optimized_weights"].values():
        assert weights[EUROPE.id] <= 0.05 + 1e-6


def test_limit_of_a_removed_asset_disappears(portfolio):
    open_page(portfolio, "optimization")
    portfolio.multiselect(key="limited_assets").set_value([EUROPE.id]).run()
    portfolio.multiselect(key="limited_countries").set_value(["France"]).run()
    open_page(portfolio, "portfolio")
    portfolio.multiselect[0].set_value([WORLD.id]).run()
    portfolio.text_input[0].set_value("SAP").run()
    get_button(portfolio, "SAP SE (SAP.DE, XETRA)").click().run()
    open_page(portfolio, "optimization")
    assert portfolio.multiselect(key="limited_assets").value == []
    assert portfolio.multiselect(key="limited_countries").value == []
    assert "Efficient frontier with limits" not in get_series(portfolio)


def test_impossible_limits_still_show_the_original_frontier(portfolio):
    open_page(portfolio, "optimization")
    portfolio.multiselect(key="limited_countries").set_value(["France"]).run()
    portfolio.slider[0].set_range(80, 100).run()
    assert not portfolio.exception
    assert "France can only be between 0.00% and 50.00%" in portfolio.error[0].value
    assert get_series(portfolio) == ["Efficient frontier", "Assets", "Current"]


def test_custom_model_with_parameters(portfolio):
    open_page(portfolio, "optimization")
    portfolio.multiselect(key="selected_models").set_value(["Mean variance"]).run()
    portfolio.number_input(key="parameter_Mean variance_risk_aversion").set_value(
        20.0
    ).run()
    assert not portfolio.exception
    assert not portfolio.error
    assert "Mean variance" in get_series(portfolio)


def get_series(app: AppTest) -> list[str]:
    return [series["name"] for series in app.echarts_chart[0].spec["series"]]
