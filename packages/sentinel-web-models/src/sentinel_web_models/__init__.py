"""Sentinel Web Models package.

Exports all public dataclasses and error types.
"""

from .crawl_result import CrawlResult
from .parse_result import Page, Link, Resource, ParseResult
from .analysis import Finding, SessionContext
from .session import Website, Session
from .snapshot import Snapshot
from .report import Report
from .errors import (
    SentinelError,
    CrawlerError,
    ParserError,
    IndexerError,
    AnalyzerError,
    ReporterError,
    StorageError,
    ConfigError,
    PluginError,
)

__all__ = [
    "CrawlResult",
    "Page",
    "Link",
    "Resource",
    "ParseResult",
    "Finding",
    "SessionContext",
    "Website",
    "Session",
    "Snapshot",
    "Report",
    "SentinelError",
    "CrawlerError",
    "ParserError",
    "IndexerError",
    "AnalyzerError",
    "ReporterError",
    "StorageError",
    "ConfigError",
    "PluginError",
]
