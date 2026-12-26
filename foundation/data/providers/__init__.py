"""Sources of asset data.

To add one, subclass `Provider` in a new file and add it to `PROVIDERS`.
"""

from foundation.data.providers.base import Provider
from foundation.data.providers.justetf import JustEtf
from foundation.data.providers.registry import ProviderRegistry
from foundation.data.providers.yahoo import YahooFinance

# The first provider that supports an asset is used. Yahoo Finance accepts any ID
# that is not an ISIN, so it has to be the last one.
PROVIDERS: tuple[Provider, ...] = (JustEtf(), YahooFinance())

__all__ = ["PROVIDERS", "JustEtf", "Provider", "ProviderRegistry", "YahooFinance"]
