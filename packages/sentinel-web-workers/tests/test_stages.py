from uuid import uuid4

import httpx
import pytest
from sentinel_web_analyzer import AnalyzerDispatcher
from sentinel_web_analyzer_integrity import IntegrityAnalyzer
from sentinel_web_analyzer_security import SecurityAnalyzer
from sentinel_web_analyzer_seo import SeoAnalyzer
from sentinel_web_config import BlobSettings, CrawlerSettings
from sentinel_web_crawler_http import HttpCrawlerClient
from sentinel_web_models import TaskEnvelope, TaskStage
from sentinel_web_parser_html import HtmlParser
from sentinel_web_reporter import ReportRenderer
from sentinel_web_storage_blob import FilesystemBlobStore
from sentinel_web_workers import PipelineStages


class RecordingQueue:
    def __init__(self) -> None:
        """Initialize a deterministic publish-only queue."""
        self.published = []

    async def publish(self, envelope: TaskEnvelope) -> str:
        self.published.append(envelope)
        return str(envelope.id)

    async def receive(self, stage: str, timeout: float = 1.0): ...

    async def acknowledge(self, stage: str, message_id: str) -> None: ...

    async def reject(self, stage: str, message_id: str, *, requeue: bool) -> None: ...

    async def close(self) -> None: ...


@pytest.mark.asyncio
async def test_artifact_reference_pipeline_produces_all_reports(tmp_path) -> None:
    html = b"<html><body><p>Hello</p></body></html>"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=html)

    queue = RecordingQueue()
    blobs = FilesystemBlobStore(BlobSettings(backend="filesystem", filesystem_path=tmp_path))
    crawler = HttpCrawlerClient(
        CrawlerSettings(max_retries=0),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    stages = PipelineStages(
        queue,
        blobs,
        crawler,
        HtmlParser(),
        AnalyzerDispatcher([SeoAnalyzer(), SecurityAnalyzer(), IntegrityAnalyzer()]),
        ReportRenderer(),
    )
    tenant_id = uuid4()
    job_id = uuid4()
    current = TaskEnvelope(
        tenant_id=tenant_id,
        job_id=job_id,
        stage=TaskStage.CRAWL,
        idempotency_key="pipeline-1",
        payload={"url": "https://example.com/"},
    )

    await stages.crawl(current)
    await stages.parse(queue.published.pop(0))
    await stages.index(queue.published.pop(0))
    await stages.analyze(queue.published.pop(0))
    await stages.report(queue.published.pop(0))

    assert await blobs.get(tenant_id, f"jobs/{job_id}/reports/report.html")
    assert await blobs.get(tenant_id, f"jobs/{job_id}/reports/report.json")
    assert await blobs.get(tenant_id, f"jobs/{job_id}/reports/report.md")


@pytest.mark.asyncio
async def test_artifact_reference_pipeline_crawls_discovered_links(tmp_path) -> None:
    html = b'<html><body><a href="https://example.com/page2">Page 2</a></body></html>'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=html)

    queue = RecordingQueue()
    blobs = FilesystemBlobStore(BlobSettings(backend="filesystem", filesystem_path=tmp_path))
    crawler = HttpCrawlerClient(
        CrawlerSettings(max_retries=0),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    stages = PipelineStages(
        queue,
        blobs,
        crawler,
        HtmlParser(),
        AnalyzerDispatcher([SeoAnalyzer()]),
        ReportRenderer(),
    )
    tenant_id = uuid4()
    job_id = uuid4()
    current = TaskEnvelope(
        tenant_id=tenant_id,
        job_id=job_id,
        stage=TaskStage.CRAWL,
        idempotency_key="pipeline-2",
        payload={"url": "https://example.com/", "depth": 0},
    )

    await stages.crawl(current)
    await stages.parse(queue.published.pop(0))
    await stages.index(queue.published.pop(0))

    assert len(queue.published) == 2
    crawl_task = next(t for t in queue.published if t.stage == TaskStage.CRAWL)
    assert crawl_task.payload["url"] == "https://example.com/page2"
    assert crawl_task.payload["depth"] == 1
