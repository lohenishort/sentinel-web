"""Lenient HTML extraction and cryptographic hashing."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from sentinel_web_models import CrawlResult, Link, Page, ParseResult, Resource

_HIDDEN_STYLE = ("display:none", "visibility:hidden", "opacity:0")


class HtmlParser:
    """Parse untrusted HTML as data without executing scripts or styles."""

    def __init__(self, max_input_bytes: int = 10_485_760) -> None:
        """Initialize a bounded lenient parser."""
        self.max_input_bytes = max_input_bytes

    def parse(self, result: CrawlResult) -> ParseResult:
        """Extract a structured page from one crawl result."""
        content = result.content or b""
        if len(content) > self.max_input_bytes:
            raise ValueError(f"Parser input exceeds {self.max_input_bytes} bytes")
        html = content.decode(_charset(result.headers), errors="replace")
        soup = BeautifulSoup(html, "lxml")

        title = _text(soup.title)

        def desc_matcher(val: str | None) -> bool:
            return bool(val and val.lower() == "description")

        description_tag = soup.find("meta", attrs={"name": desc_matcher})
        description = description_tag.get("content") if description_tag else None

        metadata: dict[str, str] = {}
        for tag in soup.find_all("meta"):
            key = tag.get("name") or tag.get("property")
            value = tag.get("content")
            if key and value:
                metadata[str(key)] = str(value)

        hidden_text = []
        for element in soup.find_all(True):
            style = str(element.get("style", "")).replace(" ", "").lower()
            is_hidden = (
                element.has_attr("hidden")
                or element.get("aria-hidden") == "true"
                or any(marker in style for marker in _HIDDEN_STYLE)
            )
            if is_hidden and (text := element.get_text(" ", strip=True)):
                hidden_text.append(text)

        visible_soup = BeautifulSoup(html, "lxml")
        for element in visible_soup(["script", "style", "noscript", "meta", "link"]):
            element.decompose()
        visible_text = visible_soup.get_text(" ", strip=True)

        links = []
        for anchor in soup.find_all("a", href=True):
            target = urljoin(result.normalized_url, str(anchor["href"]))
            links.append(
                Link(
                    target_url=target,
                    link_type=(
                        "internal"
                        if urlsplit(target).hostname == urlsplit(result.normalized_url).hostname
                        else "external"
                    ),
                    anchor_text=anchor.get_text(" ", strip=True) or None,
                    rel_attributes=" ".join(anchor.get("rel", [])) or None,
                )
            )

        resources: list[Resource] = []
        json_ld: list[str] = []
        for script in soup.find_all("script"):
            script_type = str(script.get("type", "")).lower()
            if script_type == "application/ld+json":
                if script.string:
                    json_ld.append(script.string.strip())
                continue
            resources.append(
                Resource(
                    url=urljoin(result.normalized_url, str(script.get("src", ""))),
                    resource_type="script",
                    content=script.string.strip() if script.string else None,
                )
            )
        for image in soup.find_all("img", src=True):
            resources.append(
                Resource(
                    url=urljoin(result.normalized_url, str(image["src"])),
                    resource_type="image",
                    content=str(image.get("alt", "")) or None,
                )
            )
        for stylesheet in soup.find_all("link", href=True):
            rel = [str(value).lower() for value in stylesheet.get("rel", [])]
            if "stylesheet" in rel:
                resources.append(
                    Resource(
                        url=urljoin(result.normalized_url, str(stylesheet["href"])),
                        resource_type="style",
                    )
                )

        page_hash_input = "\n".join((title or "", str(description or ""), visible_text))
        page = Page(
            url=result.url,
            normalized_url=result.normalized_url,
            title=title,
            description=str(description) if description else None,
            headers=json.dumps(result.headers, sort_keys=True),
            visible_text=visible_text,
            dom_hash=hashlib.sha256(content).hexdigest(),
            page_hash=hashlib.sha256(page_hash_input.encode()).hexdigest(),
            http_status=result.http_status,
            content_type=result.headers.get("content-type"),
            depth=result.depth,
            crawled_at=datetime.now(UTC).isoformat(),
            error=result.error,
        )
        return ParseResult(
            page=page,
            links=links,
            resources=resources,
            metadata=metadata,
            hidden_text=hidden_text,
            json_ld=json_ld,
        )


def _charset(headers: dict[str, str]) -> str:
    content_type = headers.get("content-type", "")
    for part in content_type.split(";"):
        if part.strip().lower().startswith("charset="):
            return part.split("=", 1)[1].strip()
    return "utf-8"


def _text(element: object) -> str | None:
    if element is None:
        return None
    text = element.get_text(" ", strip=True)
    return text or None
