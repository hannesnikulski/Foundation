from collections.abc import Sequence

from foundation.assets import AssetSummary
from foundation.data.providers.base import Provider


class ProviderRegistry:
    """Combines several providers, so that the app does not need to know them."""

    def __init__(self, providers: Sequence[Provider]) -> None:
        self._providers = providers

    def get(self, asset_id: str) -> Provider:
        for provider in self._providers:
            if provider.supports(asset_id):
                return provider
        raise LookupError(f"No provider supports {asset_id}")

    def list_assets(self) -> list[AssetSummary]:
        return [asset for p in self._providers for asset in p.list_assets()]

    def search(self, query: str) -> list[AssetSummary]:
        return [asset for p in self._providers for asset in p.search(query)]

    def find(self, identifier: str) -> AssetSummary | None:
        found = (provider.find(identifier) for provider in self._providers)
        return next((asset for asset in found if asset), None)
