"""Sentinel Web Models package.

Exports all public dataclasses and error types.
"""

from .analysis import SEVERITY_WEIGHTS, Finding, SessionContext
from .crawl_result import CrawlResult
from .errors import (
    AnalyzerError,
    ConfigError,
    CrawlerError,
    IndexerError,
    ParserError,
    PluginError,
    ReporterError,
    SentinelError,
    StorageError,
)
from .parse_result import Link, Page, ParseResult, Resource
from .platform import (
    ApiKeyRecord,
    Artifact,
    ArtifactKind,
    AuditEvent,
    CrawlJob,
    CrawlJobStatus,
    FrontierEntry,
    FrontierStatus,
    Membership,
    Organization,
    QueueMessage,
    Role,
    Site,
    StoredBlob,
    TaskEnvelope,
    TaskStage,
    User,
    utc_now,
)
from .report import Report
from .session import Session, Website
from .snapshot import Snapshot

__all__ = [
    "SEVERITY_WEIGHTS",
    "AnalyzerError",
    "ApiKeyRecord",
    "Artifact",
    "ArtifactKind",
    "AuditEvent",
    "ConfigError",
    "CrawlJob",
    "CrawlJobStatus",
    "CrawlResult",
    "CrawlerError",
    "Finding",
    "FrontierEntry",
    "FrontierStatus",
    "IndexerError",
    "Link",
    "Membership",
    "Organization",
    "Page",
    "ParseResult",
    "ParserError",
    "PluginError",
    "QueueMessage",
    "Report",
    "ReporterError",
    "Resource",
    "Role",
    "SentinelError",
    "Session",
    "SessionContext",
    "Site",
    "Snapshot",
    "StorageError",
    "StoredBlob",
    "TaskEnvelope",
    "TaskStage",
    "User",
    "Website",
    "utc_now",
]
