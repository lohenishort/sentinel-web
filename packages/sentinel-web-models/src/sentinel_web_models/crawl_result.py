"""Crawl result data structure.

Defines :class:`CrawlResult` which is returned by the crawler pipeline stage.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CrawlResult:
    """Represents the result of crawling a single URL.

    Attributes:
        url: The original URL that was requested.
        normalized_url: The URL after normalization (e.g., removing fragments, lowercasing).
        http_status: The HTTP status code received (e.g., 200, 404).
        headers: A dictionary of HTTP response headers.
        content: The raw response body bytes, or None if the crawl failed.
        error: An error message if the crawl failed, or None if successful.
        depth: The crawl depth level relative to the seed URLs.
    """

    url: str
    normalized_url: str
    http_status: int
    headers: dict[str, str]
    content: bytes | None = None
    error: str | None = None
    depth: int = 0

    def is_success(self) -> bool:
        """Check whether the crawl succeeded.

        A crawl is considered successful when there is no internal error
        and the HTTP status code is in the 2xx range.

        Returns:
            True if the request succeeded with a 2xx status and no error.
        """
        return self.error is None and 200 <= self.http_status < 300

    def is_http_error(self) -> bool:
        """Check whether the crawl failed with an HTTP error status.

        Returns True when there is no internal transport error but the server
        responded with a 4xx or 5xx status code.

        Returns:
            True if the server returned an HTTP error (400+).
        """
        return self.error is None and self.http_status >= 400

    def __repr__(self) -> str:
        return (
            f"CrawlResult(url={self.url!r}, normalized_url={self.normalized_url!r}, "
            f"http_status={self.http_status}, headers={self.headers!r}, "
            f"content_len={len(self.content) if self.content else None}, "
            f"error={self.error!r}, depth={self.depth})"
        )
