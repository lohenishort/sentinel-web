"""Main execution entrypoint for Redis/Celery-style distributed workers."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import sys
from uuid import uuid4

from sentinel_web_analyzer import AnalyzerDispatcher
from sentinel_web_analyzer_integrity import IntegrityAnalyzer
from sentinel_web_analyzer_security import SecurityAnalyzer
from sentinel_web_analyzer_seo import SeoAnalyzer
from sentinel_web_config import load_settings
from sentinel_web_crawler_http import HttpCrawlerClient
from sentinel_web_models import TaskStage
from sentinel_web_observability import setup_structured_logging
from sentinel_web_parser_html import HtmlParser
from sentinel_web_reporter import ReportRenderer
from sentinel_web_storage_blob import S3BlobStore
from sentinel_web_storage_postgres import PostgresRepository

from sentinel_web_workers import (
    PipelineStages,
    RedisLeaseStore,
    RedisTaskQueue,
    WorkerRunner,
)

logger = logging.getLogger("sentinel_web_workers")


async def main() -> None:
    """Bootstrap and run the worker daemon process."""
    # 1. Load settings and configure logging
    settings = load_settings()
    log_level_str = os.environ.get("SENTINEL_LOG_LEVEL", "INFO").upper()
    log_level = logging.DEBUG if log_level_str == "DEBUG" else logging.INFO
    setup_structured_logging(level=log_level)

    logger.info("Initializing Sentinel Web Workers...")

    # 2. Initialize backing connections
    storage = PostgresRepository(settings.database)
    queue = RedisTaskQueue(settings.redis)
    leases = RedisLeaseStore(settings.redis)
    blobs = S3BlobStore(settings.blobs)

    # 3. Initialize domain services
    crawler = HttpCrawlerClient(settings.crawler)
    parser = HtmlParser()
    analyzer = AnalyzerDispatcher([SeoAnalyzer(), SecurityAnalyzer(), IntegrityAnalyzer()])
    reporter = ReportRenderer()

    # 4. Connect pipeline stages
    stages = PipelineStages(
        queue=queue,
        blobs=blobs,
        crawler=crawler,
        parser=parser,
        analyzer=analyzer,
        reporter=reporter,
        storage=storage,
    )

    # 5. Build worker runners for each stage
    owner_id = f"worker-host-{uuid4()}"
    runners = [
        WorkerRunner(
            stage=TaskStage.CRAWL.value,
            queue=queue,
            leases=leases,
            settings=settings.workers,
            handler=stages.crawl,
            owner=owner_id,
        ),
        WorkerRunner(
            stage=TaskStage.PARSE.value,
            queue=queue,
            leases=leases,
            settings=settings.workers,
            handler=stages.parse,
            owner=owner_id,
        ),
        WorkerRunner(
            stage=TaskStage.INDEX.value,
            queue=queue,
            leases=leases,
            settings=settings.workers,
            handler=stages.index,
            owner=owner_id,
        ),
        WorkerRunner(
            stage=TaskStage.ANALYZE.value,
            queue=queue,
            leases=leases,
            settings=settings.workers,
            handler=stages.analyze,
            owner=owner_id,
        ),
        WorkerRunner(
            stage=TaskStage.REPORT.value,
            queue=queue,
            leases=leases,
            settings=settings.workers,
            handler=stages.report,
            owner=owner_id,
        ),
    ]

    # 6. Set up signal handlers for graceful shutdown
    loop = asyncio.get_running_loop()

    def shutdown() -> None:
        logger.info("Shutdown signal received. Stopping worker runners...")
        for runner in runners:
            runner.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, shutdown)

    # 7. Start runner tasks concurrently
    logger.info("Starting distributed worker runners for all pipeline stages...")
    tasks = [asyncio.create_task(runner.run_forever()) for runner in runners]

    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        logger.info("Workers gather task cancelled.")
    finally:
        # 8. Close backing resources
        logger.info("Closing database, queue, and client connections...")
        await queue.close()
        await leases.close()
        await storage.close()
        logger.info("Sentinel Web Workers stopped cleanly.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
