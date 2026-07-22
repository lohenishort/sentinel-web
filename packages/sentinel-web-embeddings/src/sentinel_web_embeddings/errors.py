"""Errors raised by embedding providers."""

from sentinel_web_models import SentinelError


class EmbeddingError(SentinelError):
    """Base exception for embedding generation failures."""


class EmbeddingProviderError(EmbeddingError):
    """Raised when the remote embedding provider cannot fulfill a request."""


class EmbeddingResponseError(EmbeddingError):
    """Raised when a provider response violates the embedding contract."""
