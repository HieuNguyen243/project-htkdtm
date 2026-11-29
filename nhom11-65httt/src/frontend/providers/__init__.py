"""Data and recommendation provider adapters for TV4 frontend."""

from .base import DataProvider, ProviderError, RecommendationResponse, validate_preferences
from .mock_provider import MockDataProvider
from .real_provider import RealDataProvider
from .supabase_provider import SupabaseProvider
from .ai_service import MarketAiService

__all__ = [
    "DataProvider",
    "MockDataProvider",
    "ProviderError",
    "RealDataProvider",
    "RecommendationResponse",
    "SupabaseProvider",
    "MarketAiService",
    "validate_preferences",
]

