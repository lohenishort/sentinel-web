"""Sentinel Web exception hierarchy.

Defines a base exception and specialised subclasses for each pipeline stage.
"""

from __future__ import annotations


class SentinelError(Exception):
    """Base exception for all Sentinel Web errors."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(message={self.message!r})"


class CrawlerError(SentinelError):
    """Raised when the crawler encounters a fatal error."""


class ParserError(SentinelError):
    """Raised when the parser cannot process a crawl result."""


class IndexerError(SentinelError):
    """Raised when the indexer fails to persist data."""


class AnalyzerError(SentinelError):
    """Raised when an analyzer plugin fails during analysis."""


class ReporterError(SentinelError):
    """Raised when the reporter cannot generate output."""


class StorageError(SentinelError):
    """Raised when the storage backend reports an error."""


class ConfigError(SentinelError):
    """Raised when configuration validation fails."""


class PluginError(SentinelError):
    """Raised when a plugin cannot be loaded or executed."""
