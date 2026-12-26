"""Asset data for the app: from the local database, or else from the providers."""

from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta

from foundation.assets import AssetInfo, AssetSummary, PriceHistory
from foundation.config import MaxAge
from foundation.data.providers.registry import ProviderRegistry
from foundation.data.repository import AssetRepository
from foundation.data.stored import Stored

DEFAULT_MAX_AGE = MaxAge()


class AssetDataError(Exception):
    """The data is neither stored nor available from a provider."""


class AssetService:
    """Fetches what is missing or too old, and stores it.

    If a provider fails, old data is returned together with the error.
    """

    def __init__(
        self,
        repository: AssetRepository,
        providers: ProviderRegistry,
        max_age: MaxAge = DEFAULT_MAX_AGE,
    ) -> None:
        self._repository = repository
        self._providers = providers
        self._max_age = max_age

    def get_info(self, asset_id: str, *, refresh: bool = False) -> Stored[AssetInfo]:
        return self._load(
            read=lambda: self._repository.get_info(asset_id),
            update=lambda: self._repository.save_info(
                self._providers.get(asset_id).fetch_info(asset_id)
            ),
            max_age=self._max_age.info,
            refresh=refresh,
        )

    def get_history(
        self, asset_id: str, *, refresh: bool = False
    ) -> Stored[PriceHistory]:
        self.get_info(asset_id)  # quotes can only be stored for a known asset
        return self._load(
            read=lambda: self._repository.get_history(asset_id),
            update=lambda: self._repository.save_history(
                asset_id, self._providers.get(asset_id).fetch_history(asset_id)
            ),
            max_age=self._max_age.history,
            refresh=refresh,
        )

    def list_assets(self) -> list[AssetSummary]:
        """Everything that can be selected without a search."""
        catalog = self._load(
            read=self._repository.get_catalog,
            update=lambda: self._repository.save_catalog(self._providers.list_assets()),
            max_age=self._max_age.catalog,
        ).value
        listed = {asset.id for asset in catalog}
        known = self._repository.list_known()
        return catalog + [asset for asset in known if asset.id not in listed]

    def search(self, query: str) -> list[AssetSummary]:
        """Assets that `list_assets` may not contain."""
        with _provider_errors():
            return self._providers.search(query)

    def find(self, identifier: str) -> AssetSummary | None:
        """The asset with exactly this ID or ISIN."""
        if asset := self._repository.find(identifier):
            return asset
        with _provider_errors():
            return self._providers.find(identifier)

    def add(self, asset: AssetSummary) -> None:
        """Store an asset from a search, so that `list_assets` contains it."""
        info = self.get_info(asset.id).value
        if asset.isin and not info.isin:
            self._repository.save_info(replace(info, isin=asset.isin))

    def _load[T](
        self,
        read: Callable[[], Stored[T] | None],
        update: Callable[[], None],
        max_age: timedelta,
        refresh: bool = False,
    ) -> Stored[T]:
        stored = read()
        if stored and not refresh and not stored.is_older_than(max_age):
            return stored
        try:
            with _provider_errors():
                update()
        except AssetDataError as error:
            if stored is None:
                raise
            return replace(stored, refresh_error=str(error))
        updated = read()
        assert updated is not None, "The update did not store anything"
        return updated


@contextmanager
def _provider_errors() -> Generator[None]:
    """Providers use different libraries, so any exception can occur."""
    try:
        yield
    except Exception as error:
        raise AssetDataError(str(error) or type(error).__name__) from error
