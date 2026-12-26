from dataclasses import replace
from datetime import timedelta

import pandas as pd
import pytest

from foundation.assets import AssetSummary, PriceHistory
from foundation.config import MaxAge
from foundation.data.providers import ProviderRegistry
from foundation.data.service import AssetDataError, AssetService
from tests.conftest import STOCK, STOCK_ISIN, WORLD

ALWAYS_OLD = MaxAge(timedelta(0), timedelta(0), timedelta(0))


@pytest.fixture
def impatient(repository, provider) -> AssetService:
    """Considers all stored data too old."""
    return AssetService(repository, ProviderRegistry([provider]), ALWAYS_OLD)


def test_info_survives_the_database(repository):
    repository.save_info(WORLD)
    assert repository.get_info(WORLD.id).value == WORLD


def test_saving_again_replaces_parts_and_keeps_creation_time(repository):
    repository.save_info(WORLD)
    first = repository.get_info(WORLD.id)
    changed = replace(WORLD, name="New", countries=WORLD.countries[1:])
    repository.save_info(changed)
    second = repository.get_info(WORLD.id)
    assert second.value == changed
    assert second.updated_at > first.updated_at


def test_history_is_replaced_not_appended(repository):
    repository.save_info(WORLD)
    days = pd.date_range("2024-01-01", periods=3)
    repository.save_history(
        WORLD.id, PriceHistory(pd.Series([1.0, 2.0, 3.0], days), "EUR")
    )
    repository.save_history(
        WORLD.id, PriceHistory(pd.Series([5.0, 6.0], days[1:]), "EUR")
    )
    history = repository.get_history(WORLD.id).value
    assert history.quotes.tolist() == [5.0, 6.0]
    assert history.quotes.index.tolist() == days[1:].tolist()
    assert history.currency == "EUR"


def test_stored_data_needs_no_request(service, provider):
    for _ in range(2):
        service.get_info(WORLD.id)
        service.get_history(WORLD.id)
        service.list_assets()
    assert provider.requests == ["info", "history", "list"]


def test_old_data_is_fetched_again(impatient, provider):
    impatient.get_info(WORLD.id)
    impatient.get_info(WORLD.id)
    assert provider.requests == ["info", "info"]


def test_old_data_is_used_if_the_provider_fails(impatient, provider):
    impatient.get_info(WORLD.id)
    provider.is_broken = True
    stored = impatient.get_info(WORLD.id)
    assert stored.value == WORLD
    assert stored.refresh_error == "The provider is down"


def test_missing_data_raises_if_the_provider_fails(service, provider):
    provider.is_broken = True
    with pytest.raises(AssetDataError, match="The provider is down"):
        service.get_info(WORLD.id)


def test_added_stock_is_listed_and_found_by_isin(service, provider):
    service.add(service.find(STOCK_ISIN))
    assert STOCK.id in [asset.id for asset in service.list_assets()]
    provider.is_broken = True  # both are known now
    assert service.find(STOCK_ISIN).id == STOCK.id
    assert service.find(STOCK.id).id == STOCK.id


def test_refresh_keeps_a_known_isin(service):
    service.add(AssetSummary(STOCK.id, STOCK.name, isin=STOCK_ISIN))
    assert service.get_info(STOCK.id, refresh=True).value.isin == STOCK_ISIN


def test_second_listing_of_a_stock_does_not_get_the_same_isin(repository):
    repository.save_info(replace(STOCK, isin=STOCK_ISIN))
    repository.save_info(replace(STOCK, id="SAP", isin=STOCK_ISIN))
    assert repository.get_info(STOCK.id).value.isin == STOCK_ISIN
    assert repository.get_info("SAP").value.isin is None
