"""Snapshot data contract for point-in-time page comparisons.

Defines :class:`Snapshot` used by the integrity analyzer to detect changes
over time.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Snapshot:
    """Represents a point-in-time capture of a page's observable state.

    Attributes:
        id: Database primary key, or None if not yet persisted.
        page_id: Foreign key to the page this snapshot belongs to.
        session_id: Foreign key to the crawl session that produced it.
        content_hash: Hash of the full page content.
        dom_hash: Hash of the rendered DOM structure.
        title: Page title at capture time, or None.
        description: Meta description at capture time, or None.
        http_status: HTTP status code at capture time, or None.
        link_count: Number of links found on the page.
        text_length: Length of visible text on the page.
        captured_at: ISO-8601 timestamp of when the snapshot was taken.
    """

    id: int | None = None
    page_id: int = 0
    session_id: int = 0
    content_hash: str = ""
    dom_hash: str = ""
    title: str | None = None
    description: str | None = None
    http_status: int | None = None
    link_count: int = 0
    text_length: int = 0
    captured_at: str = ""

    def __repr__(self) -> str:
        return (
            f"Snapshot(id={self.id!r}, page_id={self.page_id!r}, "
            f"session_id={self.session_id!r}, content_hash={self.content_hash!r}, "
            f"dom_hash={self.dom_hash!r}, title={self.title!r}, "
            f"http_status={self.http_status!r}, link_count={self.link_count}, "
            f"text_length={self.text_length}, captured_at={self.captured_at!r})"
        )
