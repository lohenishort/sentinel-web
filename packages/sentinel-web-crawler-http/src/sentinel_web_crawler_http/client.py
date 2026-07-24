"""Bounded passive HTTP crawler client."""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlsplit

import httpx
from sentinel_web_config import CrawlerSettings
from sentinel_web_models import CrawlResult


def _normalize_fetch_url(url: str) -> str:
    """Normalize enough of a fetch URL without coupling to the scheduler package."""
    value = url.strip()
    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"Unsupported or invalid URL: {url!r}")
    return value


_RETRYABLE_STATUS = frozenset({429, 502, 503, 504})


class HttpCrawlerClient:
    """Fetch HTTP(S) pages without executing target content."""

    def __init__(
        self,
        settings: CrawlerSettings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        """Initialize a bounded async HTTP client."""
        self.settings = settings
        self.client = client or httpx.AsyncClient(
            timeout=settings.timeout,
            follow_redirects=True,
            max_redirects=settings.max_redirects,
            headers={"User-Agent": settings.user_agent},
        )
        self._owns_client = client is None
        self._robots_cache: dict[str, tuple[Any, float]] = {}

    async def fetch(self, url: str, *, depth: int = 0) -> CrawlResult:
        """Fetch one URL with bounded retries and response size."""
        normalized_url = _normalize_fetch_url(url)
        last_error: str | None = None
        for attempt in range(self.settings.max_retries + 1):
            try:
                async with self.client.stream("GET", url) as response:
                    content = bytearray()
                    async for chunk in response.aiter_bytes():
                        content.extend(chunk)
                        if len(content) > self.settings.max_response_bytes:
                            raise ValueError(
                                f"Response exceeded {self.settings.max_response_bytes} bytes"
                            )
                    result = CrawlResult(
                        url=url,
                        normalized_url=_normalize_fetch_url(str(response.url)),
                        http_status=response.status_code,
                        headers=dict(response.headers),
                        content=bytes(content),
                        depth=depth,
                    )
                    if response.status_code not in _RETRYABLE_STATUS:
                        return result
                    last_error = f"Transient HTTP status {response.status_code}"
            except (httpx.RequestError, httpx.TooManyRedirects, ValueError) as exc:
                last_error = str(exc)
            if attempt < self.settings.max_retries:
                await asyncio.sleep(min(2**attempt, 30))
        return CrawlResult(
            url=url,
            normalized_url=normalized_url,
            http_status=0,
            headers={},
            content=None,
            error=last_error or "HTTP fetch failed",
            depth=depth,
        )

    async def is_allowed_by_robots(self, url: str) -> bool:
        """Check if URL is allowed to be crawled according to site's robots.txt."""
        import time
        from urllib.parse import urlsplit, urlunsplit
        from urllib.robotparser import RobotFileParser

        try:
            parts = urlsplit(url)
            host_key = f"{parts.scheme}://{parts.netloc}"
        except Exception:
            return False

        now = time.time()
        if host_key in self._robots_cache:
            parser, expiry = self._robots_cache[host_key]
            if now < expiry:
                return bool(parser.can_fetch(self.settings.user_agent, url))

        robots_url = urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))
        parser = RobotFileParser()
        try:
            response = await self.client.get(robots_url, timeout=5.0, follow_redirects=True)
            if response.status_code == 404:
                parser.parse([])
            elif response.status_code in {200, 201}:
                content = response.text
                parser.parse(content.splitlines())
            else:
                if response.status_code in {401, 403}:
                    parser.parse(["User-agent: *", "Disallow: /"])
                else:
                    parser.parse([])
        except Exception:
            parser.parse([])

        self._robots_cache[host_key] = (parser, now + 3600)
        return bool(parser.can_fetch(self.settings.user_agent, url))

    async def close(self) -> None:
        """Close an internally owned HTTP client."""
        if self._owns_client:
            await self.client.aclose()
