"""Artifact-reference stage handlers for the distributed vertical slice."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any
from uuid import UUID

from sentinel_web_analyzer import Analyzer
from sentinel_web_crawler_http import HttpCrawlerClient
from sentinel_web_models import (
    CrawlJobStatus,
    CrawlResult,
    Finding,
    Link,
    Page,
    ParseResult,
    Resource,
    TaskEnvelope,
    TaskStage,
)
from sentinel_web_parser_html import HtmlParser
from sentinel_web_reporter import ReportRenderer
from sentinel_web_storage import BlobStore, StorageBackend, TaskQueue


class PipelineStages:
    """Connect pipeline filters using immutable artifact references."""

    def __init__(
        self,
        queue: TaskQueue,
        blobs: BlobStore,
        crawler: HttpCrawlerClient,
        parser: HtmlParser,
        analyzer: Analyzer,
        reporter: ReportRenderer,
        storage: StorageBackend | None = None,
    ) -> None:
        """Initialize stage handlers with provider-neutral dependencies."""
        self.queue = queue
        self.blobs = blobs
        self.crawler = crawler
        self.parser = parser
        self.analyzer = analyzer
        self.reporter = reporter
        self.storage = storage

    async def crawl(self, envelope: TaskEnvelope) -> None:
        """Fetch one URL, store raw bytes, and enqueue parsing."""
        if self.storage is not None:
            job = await self.storage.get_job(envelope.tenant_id, envelope.job_id)
            if job is not None and job.status is CrawlJobStatus.QUEUED:
                async with self.storage.transaction() as transaction:
                    await transaction.update_job(
                        job.transition(CrawlJobStatus.RUNNING), expected_version=job.version
                    )
        url = str(envelope.payload["url"])
        result = await self.crawler.fetch(url, depth=int(envelope.payload.get("depth", 0)))
        if result.content is None:
            raise RuntimeError(result.error or "Crawl produced no content")
        raw_key = f"jobs/{envelope.job_id}/pages/{_page_key(result.normalized_url)}/raw.html"
        await self.blobs.put(
            envelope.tenant_id,
            raw_key,
            result.content,
            content_type=result.headers.get("content-type", "application/octet-stream"),
        )
        payload = {
            "url": result.url,
            "normalized_url": result.normalized_url,
            "http_status": result.http_status,
            "headers": result.headers,
            "depth": result.depth,
            "raw_key": raw_key,
        }
        await self._publish_next(envelope, TaskStage.PARSE, payload)

    async def parse(self, envelope: TaskEnvelope) -> None:
        """Parse raw bytes and enqueue a structured document artifact."""
        raw = await self.blobs.get(envelope.tenant_id, str(envelope.payload["raw_key"]))
        result = self.parser.parse(
            CrawlResult(
                url=str(envelope.payload["url"]),
                normalized_url=str(envelope.payload["normalized_url"]),
                http_status=int(envelope.payload["http_status"]),
                headers=dict(envelope.payload["headers"]),
                content=raw,
                depth=int(envelope.payload.get("depth", 0)),
            )
        )
        page_key = _page_key(result.page.normalized_url)
        document_key = f"jobs/{envelope.job_id}/pages/{page_key}/document.json"
        await self.blobs.put(
            envelope.tenant_id,
            document_key,
            json.dumps(_parse_result_to_dict(result), sort_keys=True).encode(),
            content_type="application/json",
        )
        await self._publish_next(
            envelope,
            TaskStage.INDEX,
            {
                "document_key": document_key,
                "raw_key": envelope.payload.get("raw_key"),
            },
        )

    async def index(self, envelope: TaskEnvelope) -> None:
        """Persist the structured document and enqueue deterministic analysis."""
        document_key = str(envelope.payload["document_key"])
        raw = await self.blobs.get(envelope.tenant_id, document_key)
        document = _parse_result_from_dict(json.loads(raw.decode("utf-8")))
        if not document.page.normalized_url:
            raise ValueError("Structured document is missing normalized_url")
        page_id: UUID | None = None
        if self.storage is not None:
            async with self.storage.transaction() as transaction:
                page_id = await transaction.persist_page(
                    envelope.tenant_id,
                    envelope.job_id,
                    document.page,
                    raw_artifact_key=_optional_string(envelope.payload.get("raw_key")),
                    document_artifact_key=document_key,
                )
                await transaction.replace_page_children(
                    envelope.tenant_id,
                    page_id,
                    document.links,
                    document.resources,
                )
        payload: dict[str, Any] = {"document_key": document_key}
        if page_id is not None:
            payload["page_id"] = str(page_id)
        await self._publish_next(envelope, TaskStage.ANALYZE, payload)

    async def analyze(self, envelope: TaskEnvelope) -> None:
        """Run deterministic analyzers and store findings as JSON."""
        document_raw = await self.blobs.get(
            envelope.tenant_id, str(envelope.payload["document_key"])
        )
        document = _parse_result_from_dict(json.loads(document_raw.decode("utf-8")))
        findings = self.analyzer.analyze(document)
        page_key = _page_key(document.page.normalized_url)
        findings_key = f"jobs/{envelope.job_id}/findings/{page_key}.json"
        await self.blobs.put(
            envelope.tenant_id,
            findings_key,
            json.dumps([asdict(finding) for finding in findings], sort_keys=True).encode(),
            content_type="application/json",
        )
        page_id = _optional_uuid(envelope.payload.get("page_id"))
        if self.storage is not None and page_id is not None:
            async with self.storage.transaction() as transaction:
                await transaction.record_findings(
                    envelope.tenant_id,
                    envelope.job_id,
                    page_id,
                    findings,
                )
        await self._publish_next(
            envelope,
            TaskStage.REPORT,
            {"findings_key": findings_key, "total_pages": 1},
        )

    async def report(self, envelope: TaskEnvelope) -> None:
        """Render and store all report formats."""
        raw = await self.blobs.get(envelope.tenant_id, str(envelope.payload["findings_key"]))
        findings = [Finding(**item) for item in json.loads(raw.decode("utf-8"))]
        outputs = self.reporter.render(findings, int(envelope.payload["total_pages"]))
        for format_name, content in outputs.items():
            content_type = {
                "html": "text/html",
                "json": "application/json",
                "markdown": "text/markdown",
            }[format_name]
            await self.blobs.put(
                envelope.tenant_id,
                f"jobs/{envelope.job_id}/reports/report.{_extension(format_name)}",
                content,
                content_type=content_type,
            )
        if self.storage is not None:
            job = await self.storage.get_job(envelope.tenant_id, envelope.job_id)
            if job is not None and job.status is CrawlJobStatus.RUNNING:
                completed = job.transition(CrawlJobStatus.COMPLETED)
                values = {
                    field_name: getattr(completed, field_name)
                    for field_name in completed.__dataclass_fields__
                }
                values["pages_crawled"] = int(envelope.payload["total_pages"])
                values["findings_count"] = len(findings)
                async with self.storage.transaction() as transaction:
                    await transaction.update_job(
                        type(completed)(**values), expected_version=job.version
                    )

    async def _publish_next(
        self,
        envelope: TaskEnvelope,
        stage: TaskStage,
        payload: dict[str, Any],
    ) -> None:
        await self.queue.publish(
            TaskEnvelope(
                tenant_id=envelope.tenant_id,
                job_id=envelope.job_id,
                stage=stage,
                idempotency_key=f"{envelope.idempotency_key}:{stage.value}",
                payload=payload,
                traceparent=envelope.traceparent,
            )
        )


def _parse_result_to_dict(result: ParseResult) -> dict[str, Any]:
    return {
        "page": asdict(result.page),
        "links": [asdict(link) for link in result.links],
        "resources": [asdict(resource) for resource in result.resources],
        "metadata": result.metadata,
        "hidden_text": result.hidden_text,
        "json_ld": result.json_ld,
    }


def _parse_result_from_dict(data: dict[str, Any]) -> ParseResult:
    return ParseResult(
        page=Page(**data["page"]),
        links=[Link(**item) for item in data.get("links", [])],
        resources=[Resource(**item) for item in data.get("resources", [])],
        metadata=data.get("metadata", {}),
        hidden_text=data.get("hidden_text", []),
        json_ld=data.get("json_ld", []),
    )


def _page_key(normalized_url: str) -> str:
    """Return a stable artifact path segment for a normalized URL."""
    return hashlib.sha256(normalized_url.encode()).hexdigest()


def _optional_string(value: object) -> str | None:
    return None if value is None else str(value)


def _optional_uuid(value: object) -> UUID | None:
    return None if value is None else UUID(str(value))


def _extension(format_name: str) -> str:
    return "md" if format_name == "markdown" else format_name
