"""Data contracts for websites and crawl sessions.

Defines :class:`Website` and :class:`Session` used to track crawl state
across pipeline stages.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Website:
    """Represents a website being monitored by Sentinel Web.

    Attributes:
        id: Database primary key, or None if not yet persisted.
        url: The seed URL of the website.
        domain: The extracted domain name.
        started_at: ISO-8601 timestamp of when the first crawl started, or None.
        finished_at: ISO-8601 timestamp of when the last crawl finished, or None.
        total_pages: Number of pages crawled across all sessions.
        total_errors: Number of crawl errors across all sessions.
    """

    id: int | None = None
    url: str = ""
    domain: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    total_pages: int = 0
    total_errors: int = 0

    def __repr__(self) -> str:
        return (
            f"Website(id={self.id!r}, url={self.url!r}, domain={self.domain!r}, "
            f"started_at={self.started_at!r}, finished_at={self.finished_at!r}, "
            f"total_pages={self.total_pages}, total_errors={self.total_errors})"
        )


@dataclass
class Session:
    """Represents a single crawl session for a website.

    Attributes:
        id: Database primary key, or None.
        website_id: Foreign key to the parent Website.
        started_at: ISO-8601 timestamp of when this session began.
        finished_at: ISO-8601 timestamp of when this session ended, or None.
        pages_crawled: Number of pages crawled in this session.
        pages_parsed: Number of pages successfully parsed in this session.
        findings_count: Number of findings generated in this session.
        config_snapshot: JSON-serialised configuration used for the session.
    """

    id: int | None = None
    website_id: int = 0
    started_at: str = ""
    finished_at: str | None = None
    pages_crawled: int = 0
    pages_parsed: int = 0
    findings_count: int = 0
    config_snapshot: str = ""

    def __repr__(self) -> str:
        return (
            f"Session(id={self.id!r}, website_id={self.website_id!r}, "
            f"started_at={self.started_at!r}, finished_at={self.finished_at!r}, "
            f"pages_crawled={self.pages_crawled}, pages_parsed={self.pages_parsed}, "
            f"findings_count={self.findings_count})"
        )
