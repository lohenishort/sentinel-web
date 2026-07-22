# Sentinel Web — Project Guide

This document serves as the project memory for the Claude Code session implementing
Sentinel Web. Read this first at the start of any session.

## Project Overview

**Sentinel Web** — A self-hostable, offline-first platform for crawling, indexing,
analyzing, and monitoring websites. Detects SEO spam, unauthorized content
modifications, suspicious behavior, and structural anomalies through passive
analysis.

- **Language:** Python 3.11+
- **Architecture:** Pipes-and-Filters (pipeline) pattern
- **Storage:** SQLite (stdlib) + Whoosh (full-text search)
- **Distribution:** pip-installable (`sentinel` CLI)
- **Target audience:** Security engineers, SEO specialists, SREs, site owners

## Source Documents (already written, read-only)

| File | Content |
|------|---------|
| `SRS.md` | Draft SRS v0.1 — 46 sections, functional/non-functional requirements |
| `SRS-Comprehensive.md` | Final SRS v1.0 — 8 user personas, Given/When/Then acceptance criteria |
| `SAD.md` | System Architecture v1.0 — detailed component design, DB schema, data flow |
| `Agile-Sprint-Plan.md` | 12-sprint Agile plan — 109 stories, 428 story points, resource allocation |

## Pipeline Stages

```
Seed URLs → CRAWLER → PARSER → INDEXER → ANALYZER → REPORTER → Files
                 ↑         |         |          |
                 |         |         v          |
                 +----new URLs---+    Findings stored to SQLite
```

**Data flow per page:**
1. Crawler: async HTTP GET → CrawlResult (url, status, headers, content, error)
2. Parser: HTML extraction → ParseResult (Page, Link[], Resource[])
3. Indexer: SQLite persist + Whoosh index → discovers new URLs → feed back to Crawler
4. Analyzer: dispatches to SEO/Security/Integrity/Historical/Link analyzers → Finding[]
5. Reporter: Jinja2/JSON/MD templates → report files

## Key Interface Contracts (from SAD §2)

```python
class Crawler:
    def __init__(self, config: dict): ...
    async def crawl(self, seed_urls: list[str]) -> AsyncIterator[CrawlResult]: ...

class Parser:
    def __init__(self, config: dict): ...
    def parse(self, crawl_result: CrawlResult) -> ParseResult: ...

class Indexer:
    def __init__(self, config: dict, backend: StorageBackend): ...
    def index(self, parse_result: ParseResult, session_id: int) -> list[str]: ...

class Analyzer:
    def __init__(self, config: dict): ...
    def analyze(self, page: Page, session_context: SessionContext) -> list[Finding]: ...

class Reporter:
    def __init__(self, config: dict): ...
    def generate(self, session_id: int) -> dict[str, str]: ...
```

## DB Schema (8 tables)
websites, sessions, pages, links, resources, snapshots, findings, reports
+ schema_version for migrations
Full DDL in SAD.md §3.2.

## Dependencies
httpx>=0.25, beautifulsoup4>=4.12, lxml>=4.9, whoosh>=2.7, jinja2>=3.1,
PyYAML>=6.0, pytest>=7.0 (dev), pytest-benchmark>=4.0 (dev)

## Team (5 people)
- Dev 1 (Senior Backend): Crawler, Indexer, Storage, CLI
- Dev 2 (Backend): Parser, Graph Engine, Analyzer Link
- Dev 3 (Security/QA): Analyzer (all), Plugin System, Testing
- Dev 4 (Full-Stack): Reporter, CLI, Docs, DevOps
- Lead (Tech Lead): Architecture, integration, code review, config
