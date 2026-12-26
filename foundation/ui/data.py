"""Cached access to the asset data, with messages for the user."""

from collections.abc import Callable, Iterable

import streamlit as st
from sqlalchemy import Engine

from foundation.assets import AssetInfo, AssetSummary, PriceHistory
from foundation.config import get_database_url
from foundation.data.database import open_database
from foundation.data.providers import PROVIDERS, ProviderRegistry
from foundation.data.repository import AssetRepository
from foundation.data.service import AssetDataError, AssetService
from foundation.data.stored import Stored

# Short, because the service decides when data is too old.
CACHE_TIME = "10m"


@st.cache_resource
def _get_engine(url: str) -> Engine:
    return open_database(url)


def get_service() -> AssetService:
    engine = _get_engine(get_database_url())
    return AssetService(AssetRepository(engine), ProviderRegistry(PROVIDERS))


@st.cache_data(ttl=CACHE_TIME, show_spinner="Loading the list of assets…")
def _load_catalog() -> list[AssetSummary]:
    return get_service().list_assets()


@st.cache_data(ttl=CACHE_TIME, show_spinner=False)
def _load_info(asset: str) -> Stored[AssetInfo]:
    return get_service().get_info(asset)


@st.cache_data(ttl=CACHE_TIME, show_spinner=False)
def _load_history(asset: str) -> Stored[PriceHistory]:
    return get_service().get_history(asset)


@st.cache_data(ttl=CACHE_TIME, show_spinner="Searching…")
def search_assets(query: str) -> list[AssetSummary]:
    return get_service().search(query)


def load_catalog() -> dict[str, AssetSummary]:
    """All assets that can be selected, by ID. Empty if they can't be loaded."""
    try:
        return {asset.id: asset for asset in _load_catalog()}
    except AssetDataError as error:
        st.error(str(error), title="Could not load the list of assets")
        return {}


def load_infos(assets: Iterable[str]) -> dict[str, AssetInfo]:
    return _load_all(assets, _load_info, "asset information")


def load_histories(assets: Iterable[str]) -> dict[str, PriceHistory]:
    return _load_all(assets, _load_history, "prices")


def add_asset(asset: AssetSummary) -> None:
    """Fetch an asset from a search, so that the catalog contains it."""
    get_service().add(asset)
    _load_catalog.clear()


def refresh_assets(assets: Iterable[str]) -> dict[str, str]:
    """Fetch everything again. Returns the errors per asset."""
    service = get_service()
    errors = {}
    for asset in assets:
        try:
            info = service.get_info(asset, refresh=True)
            history = service.get_history(asset, refresh=True)
        except AssetDataError as error:
            errors[asset] = str(error)
            continue
        if error := info.refresh_error or history.refresh_error:
            errors[asset] = error
    _load_info.clear()
    _load_history.clear()
    return errors


def _load_all[T](
    assets: Iterable[str], load: Callable[[str], Stored[T]], description: str
) -> dict[str, T]:
    """Stops the page if data is missing, because the numbers would be misleading."""
    values = {}
    failed = False
    with st.spinner(f"Loading {description}…"):
        for asset in assets:
            try:
                stored = load(asset)
            except AssetDataError as error:
                st.error(str(error), title=f"No {description} for {asset}")
                failed = True
                continue
            if stored.refresh_error:
                st.warning(
                    f"Using the data from {stored.updated_at:%d %b %Y}. "
                    f"The update failed: {stored.refresh_error}",
                    title=f"Old {description} for {asset}",
                )
            values[asset] = stored.value
    if failed:
        st.stop()
    return values
