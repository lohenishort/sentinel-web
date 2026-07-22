"""Optional embedding provider contract and 9Router integration."""

from .errors import (
    EmbeddingError,
    EmbeddingProviderError,
    EmbeddingResponseError,
)
from .protocol import Embedding, EmbeddingProvider
from .provider import NineRouterEmbeddingProvider
from .similarity import cosine_distance, cosine_similarity, l2_distance, magnitude

__all__ = [
    "Embedding",
    "EmbeddingProvider",
    "NineRouterEmbeddingProvider",
    "EmbeddingError",
    "EmbeddingProviderError",
    "EmbeddingResponseError",
    "cosine_similarity",
    "cosine_distance",
    "magnitude",
    "l2_distance",
]
