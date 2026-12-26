from abc import ABC, abstractmethod

from foundation.assets import AssetInfo, AssetSummary, PriceHistory


class Provider(ABC):
    """A source of asset data.

    Define `list_assets` or `search` in addition to the abstract methods, so that
    users can find the assets. Every asset needs an ID that is unique across
    providers and uppercase. Raise a `LookupError` if an asset has no data.
    """

    @abstractmethod
    def supports(self, asset_id: str) -> bool:
        """Whether the ID belongs to this provider. Decide by its format only."""

    @abstractmethod
    def fetch_info(self, asset_id: str) -> AssetInfo:
        """Name and composition. A stock is its own only holding.

        Use the sector names of justETF, so that sectors add up across providers.
        """

    @abstractmethod
    def fetch_history(self, asset_id: str) -> PriceHistory:
        """Daily prices in EUR with dividends reinvested."""

    def list_assets(self) -> list[AssetSummary]:
        """All assets, or nothing if there are too many to list."""
        return []

    def search(self, query: str) -> list[AssetSummary]:
        """Assets that match a name, symbol or ISIN and are not in `list_assets`."""
        return []

    def find(self, identifier: str) -> AssetSummary | None:
        """The asset with exactly this ID."""
        matches = self.search(identifier)
        return next((asset for asset in matches if asset.id == identifier), None)
