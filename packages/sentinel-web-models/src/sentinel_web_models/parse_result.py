"""Parse result data structures.

Defines :class:`Page`, :class:`Link`, :class:`Resource`, and :class:`ParseResult`
returned by the parser pipeline stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Page:
    """Represents a single parsed web page.

    Attributes:
        id: Database primary key, or None if not yet persisted.
        url: The original page URL.
        normalized_url: URL after normalization.
        website_id: Foreign key to the parent Website, or None.
        session_id: Foreign key to the crawl Session, or None.
        title: Extracted <title> text, or None.
        description: Meta description content, or None.
        headers: Raw HTTP response headers as a serialised string, or None.
        visible_text: Plain text extracted from the page body, or None.
        dom_hash: Hash of the rendered DOM structure, or None.
        page_hash: Hash of the full page content, or None.
        http_status: HTTP status code from the crawl, or None.
        content_type: MIME type from the Content-Type header, or None.
        depth: Crawl depth level.
        crawled_at: ISO-8601 timestamp of when the page was crawled, or None.
        error: Error message if the crawl failed, or None.
    """

    id: int | None = None
    url: str = ""
    normalized_url: str = ""
    website_id: int | None = None
    session_id: int | None = None
    title: str | None = None
    description: str | None = None
    headers: str | None = None
    visible_text: str | None = None
    dom_hash: str | None = None
    page_hash: str | None = None
    http_status: int | None = None
    content_type: str | None = None
    depth: int = 0
    crawled_at: str | None = None
    error: str | None = None

    def __repr__(self) -> str:
        return (
            f"Page(id={self.id!r}, url={self.url!r}, normalized_url={self.normalized_url!r}, "
            f"website_id={self.website_id!r}, session_id={self.session_id!r}, "
            f"title={self.title!r}, description={self.description!r}, "
            f"headers={self.headers!r}, visible_text_len={len(self.visible_text) if self.visible_text else None}, "
            f"dom_hash={self.dom_hash!r}, page_hash={self.page_hash!r}, "
            f"http_status={self.http_status!r}, content_type={self.content_type!r}, "
            f"depth={self.depth}, crawled_at={self.crawled_at!r}, error={self.error!r})"
        )


@dataclass
class Link:
    """Represents a hyperlink found on a parsed page.

    Attributes:
        id: Database primary key, or None.
        source_page_id: Foreign key to the source Page, or None.
        target_url: The destination URL of the link.
        link_type: Categorisation (e.g. "internal", "external", "anchor").
        anchor_text: The clickable text of the link, or None.
        rel_attributes: The rel attribute value (e.g. "nofollow"), or None.
        is_broken: Whether the link is known to be broken (404, etc.).
    """

    id: int | None = None
    source_page_id: int | None = None
    target_url: str = ""
    link_type: str = "external"
    anchor_text: str | None = None
    rel_attributes: str | None = None
    is_broken: bool = False

    def __repr__(self) -> str:
        return (
            f"Link(id={self.id!r}, source_page_id={self.source_page_id!r}, "
            f"target_url={self.target_url!r}, link_type={self.link_type!r}, "
            f"anchor_text={self.anchor_text!r}, rel_attributes={self.rel_attributes!r}, "
            f"is_broken={self.is_broken})"
        )


@dataclass
class Resource:
    """Represents a page resource such as a script, stylesheet, or image.

    Attributes:
        id: Database primary key, or None.
        page_id: Foreign key to the source Page, or None.
        url: The resource URL.
        resource_type: The type of resource (e.g. "script", "stylesheet", "image").
        content: The resource body as text, or None.
        size_bytes: Size of the resource in bytes, or None.
    """

    id: int | None = None
    page_id: int | None = None
    url: str = ""
    resource_type: str = ""
    content: str | None = None
    size_bytes: int | None = None

    def __repr__(self) -> str:
        return (
            f"Resource(id={self.id!r}, page_id={self.page_id!r}, "
            f"url={self.url!r}, resource_type={self.resource_type!r}, "
            f"size_bytes={self.size_bytes})"
        )


@dataclass
class ParseResult:
    """Container for all artefacts extracted from a single crawl result.

    Attributes:
        page: The parsed Page object.
        links: A list of Links found on the page.
        resources: A list of Resources found on the page.
    """

    page: Page
    links: list[Link] = field(default_factory=list)
    resources: list[Resource] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)
    hidden_text: list[str] = field(default_factory=list)
    json_ld: list[str] = field(default_factory=list)

    def __repr__(self) -> str:
        return (
            f"ParseResult(page={self.page!r}, links={self.links!r}, resources={self.resources!r})"
        )
