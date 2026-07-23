"""Deterministic HTTP URL normalization and crawl scoping."""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit, urlunsplit

from sentinel_web_models import CrawlerError


def normalize_url(url: str, base_url: str | None = None) -> str:
    """Normalize an absolute or base-relative HTTP(S) URL."""
    raw = url.strip()
    if base_url is not None:
        raw = urljoin(base_url, raw)
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError as exc:
        raise CrawlerError(f"Invalid URL {url!r}: {exc}") from exc
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise CrawlerError(f"Unsupported URL scheme: {parts.scheme or '(missing)'}")
    if not parts.hostname:
        raise CrawlerError("URL must include a hostname")

    hostname = parts.hostname.rstrip(".").lower()
    try:
        hostname = ipaddress.ip_address(hostname).compressed
    except ValueError:
        hostname = hostname.encode("idna").decode("ascii")
    if ":" in hostname:
        hostname = f"[{hostname}]"

    userinfo = ""
    if parts.username is not None:
        userinfo = quote(parts.username, safe="")
        if parts.password is not None:
            userinfo += f":{quote(parts.password, safe='')}"
        userinfo += "@"
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = f"{userinfo}{hostname}"
    if port is not None and not default_port:
        netloc += f":{port}"

    path = _remove_dot_segments(parts.path or "/")
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)), doseq=True)
    return urlunsplit((scheme, netloc, path, query, ""))


def same_domain(url: str, seed_url: str) -> bool:
    """Return whether two URLs have the same normalized hostname."""
    return urlsplit(normalize_url(url)).hostname == urlsplit(normalize_url(seed_url)).hostname


class URLDeduplicator:
    """Session-local normalized URL set for the offline scheduler."""

    def __init__(self, initial_urls: Iterable[str] = ()) -> None:
        """Initialize with previously scheduled URLs."""
        self._seen = {normalize_url(url) for url in initial_urls}

    def add(self, url: str) -> bool:
        """Record a URL and return true only when it was unseen."""
        normalized = normalize_url(url)
        if normalized in self._seen:
            return False
        self._seen.add(normalized)
        return True

    def __len__(self) -> int:
        """Return the count of normalized URLs seen."""
        return len(self._seen)


def _remove_dot_segments(path: str) -> str:
    segments: list[str] = []
    trailing_slash = path.endswith(("/", "/.", "/.."))
    for segment in path.split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if segments:
                segments.pop()
            continue
        segments.append(segment)
    normalized = "/" + "/".join(segments)
    if trailing_slash and normalized != "/":
        normalized += "/"
    return normalized
