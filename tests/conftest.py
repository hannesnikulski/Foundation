from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import pytest

from foundation.assets import (
    AssetInfo,
    AssetSummary,
    AssetType,
    Holding,
    Part,
    PriceHistory,
)
from foundation.data.database import open_database
from foundation.data.providers import Provider, ProviderRegistry
from foundation.data.repository import AssetRepository
from foundation.data.service import AssetService

WORLD = AssetInfo(
    id="IE00B3RBWM25",
    name="World ETF",
    type=AssetType.ETF,
    isin="IE00B3RBWM25",
    ticker="WRLD",
    countries=(Part("United States", 0.6), Part("Germany", 0.1), Part("Other", 0.3)),
    sectors=(Part("Technology", 0.4), Part("Finance", 0.6)),
    holdings=(Holding("Apple", 0.05, "US0378331005"), Holding("SAP", 0.02, "DE1")),
)
EUROPE = AssetInfo(
    id="IE00B4K48X80",
    name="Europe ETF",
    type=AssetType.ETF,
    isin="IE00B4K48X80",
    ticker="EURO",
    countries=(Part("Germany", 0.5), Part("France", 0.5)),
    sectors=(Part("Finance", 0.8),),
)
STOCK = AssetInfo(
    id="SAP.DE",
    name="SAP SE",
    type=AssetType.STOCK,
    ticker="SAP.DE",
    countries=(Part("Germany", 1.0),),
    sectors=(Part("Technology", 1.0),),
    holdings=(Holding("SAP SE", 1.0, "SAP.DE"),),
)
STOCK_ISIN = "DE0007164600"


@dataclass
class FakeProvider(Provider):
    """Works offline, counts the requests and can be broken."""

    infos: dict[str, AssetInfo] = field(
        default_factory=lambda: {info.id: info for info in (WORLD, EUROPE, STOCK)}
    )
    is_broken: bool = False
    requests: list[str] = field(default_factory=list)

    def _request(self, name: str) -> None:
        self.requests.append(name)
        if self.is_broken:
            raise ConnectionError("The provider is down")

    def supports(self, asset_id: str) -> bool:
        return True

    def fetch_info(self, asset_id: str) -> AssetInfo:
        self._request("info")
        return self.infos[asset_id]

    def fetch_history(self, asset_id: str) -> PriceHistory:
        self._request("history")
        seed = list(self.infos).index(asset_id)
        days = pd.bdate_range("2019-01-01", "2025-12-31")
        returns = np.random.default_rng(seed).normal(0.0004, 0.01, len(days))
        return PriceHistory(pd.Series((1 + returns).cumprod(), index=days), "EUR")

    def list_assets(self) -> list[AssetSummary]:
        self._request("list")
        return [AssetSummary(i.id, i.name, i.ticker) for i in (WORLD, EUROPE)]

    def search(self, query: str) -> list[AssetSummary]:
        self._request("search")
        if query not in (STOCK.id, STOCK_ISIN, "SAP"):
            return []
        isin = STOCK_ISIN if query == STOCK_ISIN else None
        return [AssetSummary(STOCK.id, STOCK.name, STOCK.ticker, "XETRA", isin)]

    def find(self, identifier: str) -> AssetSummary | None:
        return next(iter(self.search(identifier)), None)


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def repository(tmp_path) -> AssetRepository:
    return AssetRepository(open_database(f"sqlite:///{tmp_path / 'test.db'}"))


@pytest.fixture
def service(repository, provider) -> AssetService:
    return AssetService(repository, ProviderRegistry([provider]))
