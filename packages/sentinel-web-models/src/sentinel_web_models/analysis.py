"""Data contracts for the analysis stage of Sentinel Web.

Defines :class:`Finding`, :class:`SessionContext`, and the
:data:`SEVERITY_WEIGHTS` mapping used by all analyzers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SEVERITY_WEIGHTS: dict[str, int] = {
    "critical": 10,
    "high": 5,
    "medium": 3,
    "low": 1,
    "info": 0,
}


@dataclass
class Finding:
    """Represents a single analysis finding produced by an analyzer plugin.

    Attributes:
        id: Database primary key, or None if not yet persisted.
        page_id: Foreign key to the page the finding relates to, or None.
        session_id: Foreign key to the crawl session, or None.
        analyzer: Name of the analyzer that produced this finding.
        finding_type: Categorical type (e.g. "seo", "security", "integrity").
        severity: Severity level (one of "critical", "high", "medium", "low", "info").
        title: Short human-readable title of the finding.
        description: Detailed description of the issue found.
        evidence: Excerpt or snippet supporting the finding.
        recommendation: Suggested remediation action.
        location: Optional location string (CSS selector, line number, etc.).
    """

    id: int | None = None
    page_id: int | None = None
    session_id: int | None = None
    analyzer: str = ""
    finding_type: str = ""
    severity: str = "info"
    title: str = ""
    description: str = ""
    evidence: str = ""
    recommendation: str = ""
    location: str | None = None

    def severity_weight(self) -> int:
        """Return a numeric weight corresponding to the severity level.

        Uses the :data:`SEVERITY_WEIGHTS` mapping. Unknown severities are
        treated as ``info`` (weight 0).

        Returns:
            Integer weight for the current severity.
        """
        return SEVERITY_WEIGHTS.get(self.severity.lower(), 0)

    def __repr__(self) -> str:
        return (
            f"Finding(id={self.id!r}, page_id={self.page_id!r}, "
            f"session_id={self.session_id!r}, analyzer={self.analyzer!r}, "
            f"finding_type={self.finding_type!r}, severity={self.severity!r}, "
            f"title={self.title!r})"
        )


@dataclass
class SessionContext:
    """Contextual information passed to analyzers during a crawl session.

    Attributes:
        session_id: Database identifier for the current session.
        website_id: Database identifier for the website being crawled.
        seed_domain: The primary domain of the seed URLs.
        config: Arbitrary configuration dictionary consumed by analyzers.
    """

    session_id: int
    website_id: int
    seed_domain: str
    config: dict[str, Any] = field(default_factory=dict)

    def __repr__(self) -> str:
        return (
            f"SessionContext(session_id={self.session_id!r}, "
            f"website_id={self.website_id!r}, seed_domain={self.seed_domain!r})"
        )
