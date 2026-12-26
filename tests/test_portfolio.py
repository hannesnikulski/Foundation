import pytest

from foundation.assets import AssetInfo, AssetType
from foundation.portfolio.companies import merge_companies
from foundation.portfolio.exposure import (
    NO_DATA,
    Dimension,
    combine,
    get_contributions,
    get_exposures,
    get_missing_share,
)
from foundation.portfolio.file import (
    PortfolioFileError,
    read_portfolio,
    write_portfolio,
)
from foundation.portfolio.holdings import Holdings, Unit
from tests.conftest import EUROPE, STOCK, WORLD


def test_weights_are_normalised():
    assert Holdings({"A": 30, "B": 90}, Unit.AMOUNT).weights == {"A": 0.25, "B": 0.75}
    assert Holdings({"A": 0.0}).weights == {}


def test_first_asset_starts_at_100_percent_and_later_ones_at_0():
    holdings = Holdings().with_assets(["A"])
    assert holdings.values == {"A": 100.0}
    assert holdings.with_assets(["A", "B"]).values == {"A": 100.0, "B": 0.0}


def test_switching_units_keeps_the_portfolio():
    amounts = Holdings({"A": 500.0, "B": 1500.0}, Unit.AMOUNT)
    percentages = amounts.converted_to(Unit.PERCENT)
    assert percentages.values == {"A": 25.0, "B": 75.0}
    assert percentages.converted_to(Unit.AMOUNT).values == amounts.values


def test_equal_weights():
    assert Holdings({"A": 100.0, "B": 0.0}).with_equal_weights().values == {
        "A": 50.0,
        "B": 50.0,
    }


@pytest.mark.parametrize("unit", list(Unit))
def test_file_survives_export_and_import(unit):
    holdings = Holdings({"A": 40.5, "B": 59.5}, unit)
    assert read_portfolio(write_portfolio(holdings, {"A": "Ä"})) == holdings


def test_file_from_german_excel():
    holdings = read_portfolio(b"ISIN;Weight\r\na;12,5\r\nB;87,5\r\n")
    assert holdings.values == {"A": 12.5, "B": 87.5}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "not a valid CSV"),
        (b"ID,Name\nA,x", "needs the column"),
        (b"ID,Weight\n", "no assets"),
        (b"ID,Weight\n,5", "needs an ID"),
        (b"ID,Weight\nA,5\na,6", "more than once: A"),
        (b"ID,Weight\nA,101", "from 0 to 100: A"),
        (b"ID,Amount\nA,1.234", "thousands separators: A"),
    ],
)
def test_invalid_files(content, message):
    with pytest.raises(PortfolioFileError, match=message):
        read_portfolio(content)


def test_countries_add_up_across_assets():
    exposures = get_exposures([WORLD, EUROPE], Dimension.COUNTRIES)
    weights = {WORLD.id: 0.5, EUROPE.id: 0.5}
    shares = combine(get_contributions(exposures, weights)).set_index("ID")["Share"]
    assert shares.to_dict() == pytest.approx(
        {"United States": 0.3, "Germany": 0.3, "France": 0.25, "Other": 0.15}
    )
    assert shares.index[-1] == "Other"  # last, whatever its size


def test_missing_sectors_are_shown():
    exposures = get_exposures([EUROPE], Dimension.SECTORS)
    assert exposures.set_index("ID")["Share"][NO_DATA] == pytest.approx(0.2)


def test_missing_share():
    empty = AssetInfo("GOLD", "Gold", AssetType.ETF)
    for dimension in Dimension:
        assert get_missing_share(empty, dimension) == 1
        assert get_missing_share(STOCK, dimension) == 0
    assert get_missing_share(EUROPE, Dimension.SECTORS) == pytest.approx(0.2)
    # Only the largest holdings are listed, so the rest is not missing.
    assert get_missing_share(WORLD, Dimension.HOLDINGS) == 0


def test_stock_and_etf_holding_of_the_same_company_are_merged():
    infos = merge_companies({info.id: info for info in (WORLD, STOCK)})
    exposures = get_exposures(infos.values(), Dimension.HOLDINGS)
    weights = {WORLD.id: 0.5, STOCK.id: 0.5}
    top = combine(get_contributions(exposures, weights)).iloc[0]
    assert (top["ID"], top["Share"]) == ("SAP.DE", pytest.approx(0.51))
