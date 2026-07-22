# Software Requirements Specification

## Sentinel Web

### Enterprise Website Intelligence & Integrity Monitoring Platform

> **Enterprise Requirements Amendment (v2.0, authoritative):** This SRS retains the
> domain acceptance criteria below but supersedes local-only scope statements. The
> production profile is multi-tenant PostgreSQL + FastAPI + Redis + distributed
> workers + S3-compatible artifacts. SQLite + filesystem remains a supported
> offline profile.

| Field | Value |
|---|---|
| Document ID | SRS-SENTINEL-001 |
| Version | 0.1 |
| Status | Draft |
| Classification | Internal Engineering |
| Author | Architecture Team |
| Target Audience | Senior Engineers, Security Engineers, Architects, Maintainers |

---

## Table of Contents

1. Executive Summary
2. Vision
3. Goals
4. Non-Goals
5. Scope
6. Assumptions
7. Constraints
8. Architecture
9. System Context
10. Modules
11. Data Flow
12. Functional Requirements
13. Non-Functional Requirements
14. Data Model
15. Database Schema
16. Object Model
17. Graph Model
18. Crawl Pipeline
19. Index Pipeline
20. Analysis Pipeline
21. Plugin Architecture
22. Storage
23. Search
24. Link Analysis
25. Backlink Analysis
26. SEO Detection
27. Security Detection
28. Historical Analysis
29. Risk Scoring
30. Reporting
31. CLI Specification
32. REST API (Future)
33. Configuration
34. Logging
35. Error Handling
36. Security Model
37. Performance Requirements
38. Scalability Requirements
39. Reliability Requirements
40. Testing Requirements
41. Acceptance Criteria
42. Definition of Done
43. Explicit Non-Scope
44. Risks
45. Future Roadmap
46. Glossary

---

## 1. Executive Summary

Sentinel Web is a self-hostable, offline-first platform for crawling, indexing, analyzing, and monitoring websites. It detects SEO spam, unauthorized content modifications, suspicious behavior, and structural anomalies through passive analysis. The platform produces evidence-based, reproducible reports without relying on proprietary cloud services or paid APIs.

The system is decomposed into five independent pipeline stages — Crawler, Parser, Indexer, Analyzer, Reporter — connected through well-defined interfaces. An extensible plugin system allows third-party analyzers without modifying core code.

All requirements in this document use RFC 2119 key words (SHALL, SHALL NOT, SHOULD, MAY) with their standard interpretations.

---

## 2. Vision

Create an open-source platform that enables users to answer three questions about any website:

1. **What exists** on the website? (discovery, inventory, mapping)
2. **How does it change** over time? (snapshots, diffs, trends)
3. **Are those changes malicious?** (anomaly detection, evidence, scoring)

The platform positions SEO spam detection as one analysis capability among many, not its primary identity. This prevents scope creep toward SEO-tool commoditization and preserves architectural generality.

---

## 3. Goals

### 3.1 Primary Goals

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| G-001 | Crawl websites from seed URLs efficiently | Crawler completes 10,000 pages from 1 seed URL within configured constraints |
| G-002 | Build a persistent, searchable local index | Indexer stores all crawled documents; full-text search returns results within 500ms |
| G-003 | Detect SEO injection patterns | Analyzer identifies keyword stuffing, hidden content, doorway pages, spam anchors |
| G-004 | Detect unauthorized website modifications | Integrity analyzer identifies hash differences between snapshots |
| G-005 | Produce evidence-based, reproducible reports | Every finding includes supporting evidence string; same inputs produce identical reports |

### 3.2 Secondary Goals

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| G-006 | Support plugin-based analyzers | Third-party plugin can be loaded without modifying core source |
| G-007 | Maintain historical snapshots | Indexer retains all previous versions; historical analyzer can compare any two snapshots |
| G-008 | Construct and query link graphs | Graph engine returns inbound, outbound, and cross-domain relationships |
| G-009 | Support incremental crawling | Second crawl of same seed URL set skips unchanged pages |
| G-010 | Provide local full-text search | Search index returns relevant page URLs, titles, and content previews |

---

## 4. Enterprise Scope Amendment

The enterprise profile adds the following mandatory scope to the existing passive
analysis requirements:

- Multi-tenant organizations, users, memberships, roles, quotas, and tenant-scoped
  data access.
- Versioned FastAPI control-plane APIs with stable error envelopes, pagination,
  idempotency keys, cancellation, readiness, and health endpoints.
- PostgreSQL durable state with migrations, connection pooling, optimistic concurrency,
  retention, backup/restore, and tenant isolation compatible with database RLS.
- Redis queues/cache/leases and horizontally scalable workers with retries, heartbeats,
  dead-letter handling, and per-domain/per-tenant concurrency controls.
- S3-compatible immutable artifact storage with checksums, encryption metadata, and
  filesystem fallback in offline mode.
- OIDC/JWT and hashed API-key authentication, RBAC, append-only hash-chained audit,
  secret redaction, rate limits, and security event traceability.
- Structured logs, OpenTelemetry trace propagation, Prometheus metrics, SLOs, and
  operational runbooks.

These requirements are not optional SaaS features; they define the self-hostable
enterprise deployment. The offline profile remains required for local users.

## 5. Legacy Non-Goals (superseded where conflicting)

The system SHALL NOT:

| ID | Requirement |
|---|---|
| NG-001 | Exploit security vulnerabilities in target websites |
| NG-002 | Perform penetration testing or vulnerability scanning |
| NG-003 | Execute JavaScript downloaded from target websites (v1) |
| NG-004 | Execute HTML or CSS downloaded from target websites |
| NG-005 | Modify remote website content in any way |
| NG-006 | Act as a replacement for general-purpose search engines |
| NG-007 | Act as a replacement for commercial SEO tools (Ahrefs, Semrush, Moz, GSC) |
| NG-008 | Discover backlinks autonomously (requires imported datasets) |
| NG-009 | Provide multi-tenant, cloud-hosted service |
| NG-010 | Crawl protocols other than HTTP and HTTPS |

---

## 5. Scope

### 5.1 In-Scope

- HTTP/HTTPS crawling with configurable concurrency, retries, and rate limiting
- HTML parsing with metadata, link, script, and style extraction
- Persistent SQLite-based storage with snapshot support
- Whoosh-based full-text search index
- Deterministic analyzers: SEO, Security, Integrity, Link Analysis, Historical
- Plugin system for third-party analyzers
- Graph engine for site, resource, domain, and link graphs
- Report generation in HTML, JSON, and Markdown
- Imported backlink dataset analysis
- CLI interface for all operations

### 5.2 Out-of-Scope (v1)

- Browser-based JavaScript rendering
- Distributed crawling across multiple machines
- Real-time monitoring or alerting
- Multi-user authentication and authorization
- REST API (deferred to v2)
- Machine learning-based anomaly detection
- Automatic backlink discovery on the public internet
- FTP, SSH, SMB, SMTP protocol support
- SaaS / cloud-hosted deployment

---

## 6. Assumptions

| ID | Assumption | Rationale |
|---|---|---|
| A-001 | Target websites serve valid or near-valid HTML | Parser uses lenient parsing (lxml) but expects HTML structure |
| A-002 | Target websites respect standard HTTP semantics | Crawler follows RFC 7230-7235 standards |
| A-003 | Network connectivity to target websites is available | Crawler SHALL fail gracefully on network errors |
| A-004 | Storage space is adequate for crawled content | User configures storage limits; no automatic eviction |
| A-005 | Python 3.11+ runtime is available on target OS | Required for type hints, pattern matching, and async support |
| A-006 | User has authority to crawl target websites | System does not enforce legal compliance |
| A-007 | Backlink datasets are imported in CSV or JSON format | No web-scale backlink discovery |

---

## 7. Constraints

| ID | Constraint | Impact |
|---|---|---|
| C-001 | No JavaScript execution engine | Cannot analyze client-rendered content (v1) |
| C-002 | SQLite as primary storage | Single-writer contention; no built-in replication |
| C-003 | Single-process architecture | No distributed crawling (v1) |
| C-004 | Whoosh for full-text search | Single-machine search; no distributed indexing |
| C-005 | Plugin isolation via process boundaries | Plugins run in subprocesses with serialized communication |
| C-006 | Deterministic analysis only | No probabilistic or ML-based detection in v1 |

---

## 8. Architecture

### 8.1 High-Level Architecture

```mermaid
flowchart LR
    SEED["Seed URLs"] --> CR["Crawler"]
    CR --> RAW["Raw HTTP Response"]
    RAW --> PA["Parser"]
    PA --> DOC["Document"]
    DOC --> IX["Indexer"]
    IX --> IDOC["Indexed Document"]
    IDOC --> AN["Analyzer"]
    AN --> FI["Finding[]"]
    FI --> RE["Reporter"]
    RE --> RPT["Report"]
```

Each stage is independently testable, replaceable, and has a defined interface contract.

### 8.2 Module Dependency Graph

```mermaid
flowchart TD
    CLI --> CR
    CLI --> AN
    CLI --> RE
    CR --> HTTP["HTTP Client"]
    CR --> ROB["Robots.txt Parser"]
    CR --> SCH["Scheduler"]
    PA --> HTMLP["HTML Parser"]
    IX --> STO["SQLite Storage"]
    IX --> SRCH["Whoosh Search"]
    AN --> SEO["SEO Analyzer"]
    AN --> SEC["Security Analyzer"]
    AN --> INT["Integrity Analyzer"]
    AN --> LA["Link Analyzer"]
    AN --> HA["Historical Analyzer"]
    AN --> PLG["Plugin System"]
    RE --> HTMLR["HTML Reporter"]
    RE --> JSONR["JSON Reporter"]
    RE --> MDR["Markdown Reporter"]
    GE["Graph Engine"] --> IX
    PLG --> GE
```

### 8.3 Architectural Principles

1. **Pipeline isolation**: Each stage reads from its predecessor's output queue; no stage calls another stage's internal methods.
2. **Deterministic processing**: Given identical inputs and configuration, every stage produces identical outputs.
3. **Fail-stop on invariant violation**: If a stage receives malformed input that violates its contract, it SHALL raise an exception rather than silently degrading.
4. **No shared mutable state between pipeline stages**: Concurrency is handled within stages; stages communicate via serialized data objects.

---

## 9. System Context

```mermaid
flowchart LR
    USER["User (CLI)"] --> SW["Sentinel Web"]
    SW --> TARGET["Target Website (HTTP/HTTPS)"]
    SW --> FS["Local Filesystem (Storage, Index, Reports)"]
    BLD["Backlink Dataset (CSV/JSON)"] --> SW
    PLUGIN["Third-Party Plugins"] --> SW
```

Sentinel Web operates as a standalone process on the user's machine. It initiates outbound HTTP connections to target websites. All storage is local. Plugins are loaded from the local filesystem at startup.

---

## 10. Modules

### 10.1 Module Inventory

| Module | Responsibility | Dependencies |
|---|---|---|
| Crawler | HTTP requests, robots.txt compliance, URL normalization, scheduling, deduplication | httpx, urlparse |
| Parser | HTML parsing, metadata extraction, text extraction, link/resource discovery | beautifulsoup4, lxml |
| Indexer | SQLite persistence, snapshot management, full-text search index | sqlite3, whoosh |
| Analyzer | SEO/security/integrity/historical/link analysis, plugin dispatch | None |
| Reporter | HTML/JSON/Markdown rendering, risk scoring, statistics | jinja2 |
| Graph Engine | Site/domain/resource/link graph construction and query | None |
| Plugin System | Plugin lifecycle management, isolation, discovery | None |
| CLI | Command-line interface, configuration loading, pipeline orchestration | argparse |

### 10.2 Module Interface Contracts

Every module SHALL expose a single public entry point class with the following pattern:

```
class ModuleName:
    def __init__(self, config: dict): ...
    def execute(self, input: InputType) -> OutputType: ...
```

Modules SHALL NOT depend on internal implementation details of other modules.

---

## 11. Data Flow

### 11.1 Crawl Session Data Flow

```mermaid
sequenceDiagram
    participant CLI
    participant CR as Crawler
    participant PA as Parser
    participant IX as Indexer
    participant AN as Analyzer
    participant RE as Reporter

    CLI->>CR: crawl(seed_urls, config)
    loop per page
        CR->>CR: fetch HTTP response
        CR->>PA: (url, status, headers, content)
        PA->>PA: parse HTML
        PA->>IX: (Page, Link[], Resource[])
        IX->>IX: persist to SQLite
        IX->>IX: index in Whoosh
        IX->>CR: schedule discovered URLs
        IX->>AN: (Page, Links, Resources)
        AN->>AN: run enabled analyzers
        AN->>IX: store Finding[]
    end
    CLI->>RE: generate(pages, findings)
    RE->>RE: render reports
    RE->>FS: write report files
```

### 11.2 Data Flow Per URL

1. Crawler receives normalized URL from scheduler
2. Crawler checks robots.txt compliance
3. Crawler sends HTTP GET request with configured headers
4. Crawler applies retry logic on transient failures
5. Crawler returns `(url, status_code, headers, content, error)` tuple
6. Parser receives raw HTTP response
7. Parser extracts title, description, visible text, links, scripts, styles, images
8. Parser computes DOM hash and content hash
9. Parser returns `(Page, Link[], Resource[])` triple
10. Indexer persists all objects to SQLite
11. Indexer updates Whoosh search index
12. Indexer discovers new URLs from extracted links and feeds them to scheduler
13. Analyzer receives Page + metadata and runs each enabled detector
14. Analyzer returns `Finding[]` to Indexer for persistence
15. Reporter reads all stored data and generates output files

---

## 12. Functional Requirements

### 12.1 Crawler Requirements

| ID | Requirement | RFC 2119 |
|---|---|---|
| CR-001 | Crawler SHALL send HTTP GET requests to provided seed URLs | SHALL |
| CR-002 | Crawler SHALL support concurrent requests with configurable worker count | SHALL |
| CR-003 | Crawler SHALL normalize every URL before scheduling (lowercase scheme/host, remove fragment, sort query params, collapse path) | SHALL |
| CR-004 | Crawler SHALL detect and avoid duplicate requests based on normalized URL | SHALL |
| CR-005 | Crawler SHALL detect redirect loops (max 10 redirects per request) | SHALL |
| CR-006 | Crawler SHALL respect robots.txt directives when configured to comply | SHALL |
| CR-007 | Crawler SHALL retry transient HTTP errors (429, 502, 503, 504) up to N times | SHALL |
| CR-008 | Crawler SHALL support configurable timeout per request | SHALL |
| CR-009 | Crawler SHALL support configurable crawl depth limit | SHALL |
| CR-010 | Crawler SHALL support configurable User-Agent string | SHALL |
| CR-011 | Crawler SHALL support Cookie-based authentication | SHALL |
| CR-012 | Crawler SHALL support HTTP Basic authentication | SHALL |
| CR-013 | Crawler SHALL support Bearer token authentication | SHALL |
| CR-014 | Crawler SHALL NOT crawl URLs outside the seed domain(s) unless configured | SHALL NOT |
| CR-015 | Crawler SHALL NOT execute JavaScript embedded in crawled pages | SHALL NOT |
| CR-016 | Crawler SHALL support incremental crawling by comparing previously indexed URLs | SHALL |
| CR-017 | Crawler SHALL support resume from interrupted state using persisted URL queue | SHALL |

### 12.2 Parser Requirements

| ID | Requirement | RFC 2119 |
|---|---|---|
| PR-001 | Parser SHALL extract `<title>` element text | SHALL |
| PR-002 | Parser SHALL extract `<meta name="description">` content attribute | SHALL |
| PR-003 | Parser SHALL extract all visible text (excluding script, style, noscript, meta, link elements) | SHALL |
| PR-004 | Parser SHALL extract all `<a href>` links with anchor text and rel attributes | SHALL |
| PR-005 | Parser SHALL extract all `<script>` tags (both inline content and src URLs) | SHALL |
| PR-006 | Parser SHALL extract all `<img>` tags with src and alt attributes | SHALL |
| PR-007 | Parser SHALL extract all `<link rel="stylesheet">` URLs | SHALL |
| PR-008 | Parser SHALL extract `<script type="application/ld+json">` structured data | SHALL |
| PR-009 | Parser SHALL compute a SHA-256 hash of the raw DOM HTML | SHALL |
| PR-010 | Parser SHALL compute a SHA-256 hash of (title + description + visible text) | SHALL |
| PR-011 | Parser SHALL parse malformed HTML without raising exceptions (lenient mode) | SHALL |
| PR-012 | Parser SHALL normalize relative URLs to absolute URLs using base URL | SHALL |
| PR-013 | Parser SHALL extract `<meta>` tags by name and property attributes | SHALL |
| PR-014 | Parser SHALL extract elements with hidden CSS attributes (display:none, visibility:hidden, opacity:0) | SHALL |

### 12.3 Indexer Requirements

| ID | Requirement | RFC 2119 |
|---|---|---|
| IX-001 | Indexer SHALL persist all Page, Link, Resource, Snapshot, Finding, Report objects to SQLite | SHALL |
| IX-002 | Indexer SHALL maintain a full-text search index using Whoosh | SHALL |
| IX-003 | Indexer SHALL reject duplicate normalized URLs within the same session | SHALL |
| IX-004 | Indexer SHALL support transactional commits for related object groups (Page + Links + Resources) | SHALL |
| IX-005 | Indexer SHALL support schema migrations via versioned migration scripts | SHALL |
| IX-006 | Indexer SHALL maintain version history for each URL across sessions | SHALL |
| IX-007 | Indexer SHALL compute and store a Snapshot for every crawled page | SHALL |
| IX-008 | Indexer SHOULD support PostgreSQL and MySQL as alternative storage backends | SHOULD |

### 12.4 Analyzer Requirements

| ID | Requirement | RFC 2119 |
|---|---|---|
| AN-001 | Analyzer SHALL execute each enabled analysis plugin against every crawled page | SHALL |
| AN-002 | Analyzer SHALL produce deterministic findings (same page + same config = same findings) | SHALL |
| AN-003 | Analyzer SHALL include supporting evidence in every Finding | SHALL |
| AN-004 | Analyzer SHALL assign a severity level to every Finding (critical, high, medium, low, info) | SHALL |
| AN-005 | Analyzer SHALL skip analysis for pages that returned HTTP errors (status >= 400) | SHALL |
| AN-006 | Analyzer SHALL respect the enabled_analyzers configuration list | SHALL |
| AN-007 | Analyzer SHALL report plugin execution failures without aborting the pipeline | SHALL |

### 12.5 Reporter Requirements

| ID | Requirement | RFC 2119 |
|---|---|---|
| RE-001 | Reporter SHALL generate reports in HTML, JSON, and Markdown formats | SHALL |
| RE-002 | Reporter SHALL include executive summary, risk score, statistics, all findings with evidence, recommendations, timeline, and configuration snapshot | SHALL |
| RE-003 | Reporter SHALL calculate risk score based on finding severity counts weighted against total pages | SHALL |
| RE-004 | Reporter SHALL sort findings by severity (critical first) in human-readable formats | SHALL |
| RE-005 | Reporter SHALL group findings by analyzer and type | SHALL |
| RE-006 | Reporter SHALL sanitize all output to prevent HTML injection in generated reports | SHALL |

---

## 13. Non-Functional Requirements

### 13.1 Performance

| ID | Requirement | Target |
|---|---|---|
| NFR-001 | System SHALL crawl and index 10,000 pages from a single origin domain | Within 30 minutes on consumer hardware |
| NFR-002 | Memory usage SHALL NOT exceed 500 MB during a 10,000-page crawl | Resident Set Size (RSS) |
| NFR-003 | Full-text search queries SHALL return results within 500ms | P95 latency |
| NFR-004 | Report generation for 10,000 pages with 1,000 findings SHALL complete within 30 seconds | Wall clock time |
| NFR-005 | Concurrent request count SHALL be configurable between 1 and 50 | User-configurable |

### 13.2 Portability

| ID | Requirement |
|---|---|
| NFR-006 | System SHALL run on Linux (x86_64, aarch64), Windows (x86_64), and macOS (x86_64, arm64) |
| NFR-007 | System SHALL NOT depend on platform-specific system calls |
| NFR-008 | System SHALL be installable via `pip install sentinel-web` |

### 13.3 Reliability

| ID | Requirement |
|---|---|
| NFR-009 | System SHALL not lose previously persisted data if the process is terminated mid-crawl |
| NFR-010 | System SHALL recover from network interruptions and continue crawling when connectivity is restored |
| NFR-011 | System SHALL validate all external inputs (URLs, file imports, config values) before processing |

### 13.4 Security

| ID | Requirement |
|---|---|
| NFR-012 | System SHALL never execute JavaScript, HTML, or CSS obtained from crawled websites |
| NFR-013 | System SHALL sanitize all data before inserting into report templates (anti-XSS) |
| NFR-014 | System SHALL validate all plugin code signatures before loading (if signed) |
| NFR-015 | System SHALL isolate plugins in subprocesses with serialized communication |

---

## 14. Data Model

### 14.1 Entity-Relationship Diagram

```mermaid
erDiagram
    Website ||--o{ Session : has
    Session ||--o{ Page : contains
    Session ||--o{ Finding : produces
    Session ||--|| Report : generates
    Page ||--o{ Link : has
    Page ||--o{ Resource : includes
    Page ||--o{ Snapshot : archived_as
    Page ||--o{ Finding : triggers
```

### 14.2 Entity Definitions

#### Website

Represents a single target domain/crawl target.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| url | TEXT | No | Original seed URL |
| domain | TEXT | No | Extracted domain (urlparse.netloc) |
| started_at | TEXT (ISO 8601) | Yes | Crawl start timestamp |
| finished_at | TEXT (ISO 8601) | Yes | Crawl completion timestamp |
| total_pages | INTEGER | No | Total pages successfully crawled |
| total_errors | INTEGER | No | Total pages with errors |

#### Session

A single crawl-and-analysis run against one Website.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| website_id | INTEGER (FK) | No | References Website.id |
| started_at | TEXT (ISO 8601) | No | Session start timestamp |
| finished_at | TEXT (ISO 8601) | Yes | Session end timestamp |
| pages_crawled | INTEGER | No | Count of pages attempted |
| pages_parsed | INTEGER | No | Count of pages successfully parsed |
| findings_count | INTEGER | No | Total findings generated |
| config_snapshot | TEXT | No | JSON dump of active configuration |

#### Page

A single URL crawled during a session.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| url | TEXT | No | Original URL (before normalization) |
| normalized_url | TEXT | No | Normalized URL (after normalization rules) |
| website_id | INTEGER (FK) | No | References Website.id |
| session_id | INTEGER (FK) | No | References Session.id |
| title | TEXT | Yes | Extracted `<title>` content |
| description | TEXT | Yes | Extracted meta description |
| headers | TEXT | Yes | JSON-encoded HTTP response headers |
| visible_text | TEXT | Yes | Extracted visible text (max 100KB) |
| dom_hash | TEXT | Yes | SHA-256 of raw HTML |
| page_hash | TEXT | Yes | SHA-256 of (title + description + visible text) |
| http_status | INTEGER | Yes | HTTP response status code |
| content_type | TEXT | Yes | Value of Content-Type header |
| depth | INTEGER | No | Crawl depth from seed URL (seed = 0) |
| crawled_at | TEXT (ISO 8601) | Yes | Timestamp of crawl |
| error | TEXT | Yes | Error message if crawl failed |

#### Link

A hyperlink discovered on a Page.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| source_page_id | INTEGER (FK) | No | References Page.id |
| target_url | TEXT | No | Absolute target URL |
| link_type | TEXT | No | Enum: "internal" or "external" |
| anchor_text | TEXT | Yes | Visible anchor text |
| rel_attributes | TEXT | Yes | Space-joined rel attribute values |
| is_broken | INTEGER | No | Boolean: 0 = unknown/unchecked, 1 = confirmed broken |

#### Resource

A non-HTML resource referenced by a Page (script, stylesheet, image).

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| page_id | INTEGER (FK) | No | References Page.id |
| url | TEXT | No | Resource URL (absolute) |
| resource_type | TEXT | No | Enum: "script", "style", "image" |
| content | TEXT | Yes | Inline content (for inline scripts/styles) |
| size_bytes | INTEGER | Yes | Content length in bytes |

#### Snapshot

A historical record of a Page's state at a point in time.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| page_id | INTEGER (FK) | No | References Page.id |
| session_id | INTEGER (FK) | No | References Session.id |
| content_hash | TEXT | No | SHA-256 of (title + description + visible text) |
| dom_hash | TEXT | No | SHA-256 of raw HTML |
| title | TEXT | Yes | Title at snapshot time |
| description | TEXT | Yes | Description at snapshot time |
| http_status | INTEGER | Yes | HTTP status at snapshot time |
| link_count | INTEGER | No | Number of links found on page |
| text_length | INTEGER | No | Length of visible text in characters |
| captured_at | TEXT (ISO 8601) | No | Snapshot timestamp |

#### Finding

A single anomaly or observation produced by an analyzer.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| page_id | INTEGER (FK) | Yes | References Page.id (NULL for global findings) |
| session_id | INTEGER (FK) | No | References Session.id |
| analyzer | TEXT | No | Name of the analyzer that produced this finding |
| finding_type | TEXT | No | Machine-readable type identifier (e.g., "keyword_stuffing") |
| severity | TEXT | No | Enum: "critical", "high", "medium", "low", "info" |
| title | TEXT | No | Human-readable short title (max 200 chars) |
| description | TEXT | No | Detailed description (max 2000 chars) |
| evidence | TEXT | No | Supporting evidence string (max 5000 chars) |
| recommendation | TEXT | No | Remediation guidance (max 2000 chars) |
| location | TEXT | Yes | Specific location within page (CSS selector or line number) |

#### Report

A generated report for a Session.

| Field | Type | Nullable | Description |
|---|---|---|---|
| id | INTEGER (PK) | No | Auto-increment primary key |
| website_id | INTEGER (FK) | No | References Website.id |
| session_id | INTEGER (FK) | No | References Session.id |
| generated_at | TEXT (ISO 8601) | No | Generation timestamp |
| executive_summary | TEXT | No | Summary paragraph |
| risk_score | REAL | No | Computed risk score (0.0 - 100.0) |
| total_pages | INTEGER | No | Total pages in session |
| total_findings | INTEGER | No | Total findings in session |
| total_errors | INTEGER | No | Total page errors |
| findings_by_severity | TEXT | Yes | JSON: severity -> count |
| statistics | TEXT | Yes | JSON: detailed statistics |
| timeline | TEXT | Yes | JSON: session timeline |
| configuration | TEXT | Yes | JSON: configuration snapshot |
| recommendations | TEXT | Yes | JSON: grouped recommendations |
| html_output | TEXT | Yes | Rendered HTML report |
| json_output | TEXT | Yes | Rendered JSON report |
| markdown_output | TEXT | Yes | Rendered Markdown report |

---

## 15. Database Schema

### 15.1 SQLite DDL

```sql
CREATE TABLE IF NOT EXISTS websites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    domain TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    total_pages INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    website_id INTEGER NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    pages_crawled INTEGER DEFAULT 0,
    pages_parsed INTEGER DEFAULT 0,
    findings_count INTEGER DEFAULT 0,
    config_snapshot TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    normalized_url TEXT NOT NULL,
    website_id INTEGER NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    title TEXT,
    description TEXT,
    headers TEXT,
    visible_text TEXT,
    dom_hash TEXT,
    page_hash TEXT,
    http_status INTEGER,
    content_type TEXT,
    depth INTEGER DEFAULT 0,
    crawled_at TEXT,
    error TEXT
);

CREATE INDEX IF NOT EXISTS idx_pages_normalized_url ON pages(normalized_url);
CREATE INDEX IF NOT EXISTS idx_pages_session_id ON pages(session_id);
CREATE INDEX IF NOT EXISTS idx_pages_dom_hash ON pages(dom_hash);
CREATE INDEX IF NOT EXISTS idx_pages_page_hash ON pages(page_hash);

CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    content TEXT,
    size_bytes INTEGER
);

CREATE INDEX IF NOT EXISTS idx_resources_page_id ON resources(page_id);

CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    target_url TEXT NOT NULL,
    link_type TEXT DEFAULT 'external',
    anchor_text TEXT,
    rel_attributes TEXT,
    is_broken INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_page_id);
CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_url);

CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    content_hash TEXT NOT NULL,
    dom_hash TEXT NOT NULL,
    title TEXT,
    description TEXT,
    http_status INTEGER,
    link_count INTEGER DEFAULT 0,
    text_length INTEGER DEFAULT 0,
    captured_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_snapshots_page ON snapshots(page_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_session ON snapshots(session_id);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER REFERENCES pages(id) ON DELETE SET NULL,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    analyzer TEXT NOT NULL,
    finding_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    location TEXT
);

CREATE INDEX IF NOT EXISTS idx_findings_session ON findings(session_id);
CREATE INDEX IF NOT EXISTS idx_findings_severity ON findings(severity);
CREATE INDEX IF NOT EXISTS idx_findings_type ON findings(finding_type);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    website_id INTEGER NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    generated_at TEXT NOT NULL,
    executive_summary TEXT DEFAULT '',
    risk_score REAL DEFAULT 0.0,
    total_pages INTEGER DEFAULT 0,
    total_findings INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0,
    findings_by_severity TEXT,
    statistics TEXT,
    timeline TEXT,
    configuration TEXT,
    recommendations TEXT,
    html_output TEXT,
    json_output TEXT,
    markdown_output TEXT
);
```

### 15.2 Schema Versioning

The schema SHALL include a `schema_version` table:

```sql
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL,
    description TEXT
);
```

Migration scripts SHALL be sequentially numbered and applied in order on connect.

---

## 16. Object Model

The object model mirrors the database schema but uses idiomatic language-native types (Python dataclasses). No behavior is attached to data objects — they are pure data carriers.

```python
@dataclass
class Page:
    url: str
    normalized_url: str
    website_id: int
    session_id: int
    title: Optional[str] = None
    description: Optional[str] = None
    headers: Optional[str] = None          # JSON-encoded dict
    visible_text: Optional[str] = None
    dom_hash: Optional[str] = None
    page_hash: Optional[str] = None
    http_status: Optional[int] = None
    content_type: Optional[str] = None
    depth: int = 0
    crawled_at: Optional[datetime] = None
    error: Optional[str] = None
    id: Optional[int] = None
```

All dataclass objects follow this pattern:
- Fields match database columns exactly
- `id` is Optional[int] (None before persistence, set after INSERT)
- Timestamps are `datetime` objects (serialized to ISO 8601 for storage)
- No methods except `__post_init__` for validation
- Validation is limited to type checks and enum value verification

---

## 17. Graph Model

### 17.1 Graph Types

```mermaid
flowchart LR
    subgraph "Site Graph"
        P1["Page A"] --> P2["Page B"]
        P1 --> P3["Page C"]
    end

    subgraph "Resource Graph"
        P1 --> S1["script.js"]
        P1 --> C1["style.css"]
        P1 --> I1["image.png"]
    end

    subgraph "Domain Graph"
        D1["example.com"] --> D2["cdn.example.com"]
        D1 --> D3["analytics.com"]
    end

    subgraph "Link Graph"
        P1 --> URL1["https://external.com/page"]
        P1 --> URL2["https://other.org/resource"]
    end
```

### 17.2 Graph Operations

All graphs SHALL support:

| Operation | Input | Output | Description |
|---|---|---|---|
| get_outbound(page_id) | page_id | list of (target, type) | All outbound edges from a page |
| get_inbound(page_id) | page_id | list of (source_page_id) | All inbound edges to a page |
| get_domain_connections(domain) | domain_str | set of domains | All domains connected via links |
| get_external_domains(page_id) | page_id | set of domains | External domains linked from a page |
| export_graphml(type) | graph_type | GraphML string | Full graph export in GraphML format |

### 17.3 Graph Storage

Graph data SHALL be derived from the Link and Resource tables in SQLite at query time. Materialized graph storage is deferred to v2.

---

## 18. Crawl Pipeline

### 18.1 Scheduler State Machine

```mermaid
stateDiagram-v2
    [*] --> INITIALIZED: seeds added
    INITIALIZED --> RUNNING: crawl() called
    RUNNING --> FETCHING: url dequeued
    FETCHING --> PARSING: response received
    PARSING --> SCHEDULING: urls extracted
    SCHEDULING --> RUNNING: urls enqueued
    RUNNING --> DRAINING: queue empty
    DRAINING --> COMPLETED: no pending
    RUNNING --> STOPPED: stop() called
    FETCHING --> ERROR: network/HTTP failure
    ERROR --> RUNNING: retry available
    ERROR --> SCHEDULING: retries exhausted
    COMPLETED --> [*]
    STOPPED --> [*]
```

### 18.2 URL Normalization Rules

Every URL SHALL pass through the following normalization pipeline before scheduling:

1. Strip leading/trailing whitespace
2. Default scheme to `https` if missing
3. Reject non-http(s) schemes (return None)
4. Lowercase netloc (domain)
5. Remove fragment identifier (#)
6. Sort query parameters alphabetically
7. Collapse path: remove `.` segments, resolve `..` segments
8. Remove trailing slash (except root path `/`)
9. If base_url provided, resolve relative URL via urljoin

### 18.3 Crawl Limits

| Parameter | Default | Range | Behavior |
|---|---|---|---|
| max_depth | 3 | 0-100 | Pages beyond max_depth are not queued |
| max_pages | Unlimited | 1-1000000 | Hard limit on total pages crawled per session |
| max_concurrent | 5 | 1-50 | Maximum concurrent HTTP requests |
| request_timeout | 30s | 1-300s | Per-request timeout |
| max_retries | 3 | 0-10 | Retry count for transient failures |
| max_redirects | 10 | 0-20 | Follow redirect chain limit |

### 18.4 Robots.txt Compliance

When `robots_policy` is set to `"comply"`:

- Crawler SHALL fetch `https://<domain>/robots.txt` before first request
- Crawler SHALL cache robots.txt for 1 hour
- Crawler SHALL respect `Disallow` directives
- Crawler SHALL respect `Crawl-Delay` directives
- If robots.txt is unreachable, crawler MAY proceed (assume allowed)
- When `robots_policy` is `"ignore"`, no robots.txt checks are performed

---

## 19. Index Pipeline

```mermaid
flowchart LR
    DOC["Document\n(Page + Links + Resources)"] --> VAL["Validate"]
    VAL --> DEDUP["Deduplicate (normalized URL)"]
    DEDUP --> INSERT["INSERT into SQLite"]
    INSERT --> HASH["Compute/Snapshot"]
    HASH --> WHOOSH["Index in Whoosh"]
    WHOOSH --> DISCOVER["Schedule discovered URLs"]
```

### 19.1 Deduplication

Indexer SHALL maintain an in-memory `set[str]` of normalized URLs already scheduled in the current session. Before inserting a Page, Indexer SHALL check:

1. Is `normalized_url` in the current session's set? If yes, skip.
2. Has this `normalized_url` been indexed in a previous session? If yes, create a new Snapshot but update page hash for comparison.

### 19.2 Snapshot Rules

- Every page INSERT SHALL create a corresponding Snapshot row
- Snapshot.content_hash = Page.page_hash
- Snapshot.dom_hash = Page.dom_hash
- Snapshot.captured_at = current UTC timestamp

---

## 20. Analysis Pipeline

```mermaid
flowchart LR
    IDOC["Indexed Document"] --> DISPATCH["Dispatch to enabled analyzers"]
    DISPATCH --> SEO
    DISPATCH --> SEC
    DISPATCH --> INT
    DISPATCH --> LA
    DISPATCH --> HA
    DISPATCH --> PLUGIN["Plugin Analyzers"]
    SEO --> COLLECT["Collect Finding[]"]
    SEC --> COLLECT
    INT --> COLLECT
    LA --> COLLECT
    HA --> COLLECT
    PLUGIN --> COLLECT
    COLLECT --> PERSIST["Persist to SQLite"]
```

### 20.1 Analysis Invariants

1. Every analyzer receives the same Page object
2. Analyzers SHALL NOT modify the Page object
3. Analyzers SHALL NOT communicate with each other
4. Analyzer failures SHALL NOT prevent other analyzers from running
5. Findings SHALL include the analyzer name for traceability

---

## 21. Plugin Architecture

### 21.1 Plugin Lifecycle

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED: filesystem scan
    DISCOVERED --> LOADED: __init__ success
    LOADED --> INITIALIZED: initialize() success
    INITIALIZED --> ACTIVE: metadata() ok
    ACTIVE --> ACTIVE: analyze(document)
    ACTIVE --> ERROR: exception raised
    ERROR --> ACTIVE: reset()
    LOADED --> ERROR: initialization failed
    ERROR --> UNLOADED: disabled
    UNLOADED --> [*]
```

### 21.2 Plugin Interface

Every plugin SHALL implement:

```python
def initialize(config: dict) -> None:
    """Called once at startup. Raise on fatal misconfiguration."""

def analyze(document: dict) -> list[Finding]:
    """Analyze a single document. Return zero or more Findings."""

def metadata() -> dict:
    """Return plugin metadata: name, version, description, author."""

def version() -> str:
    """Return semantic version string."""
```

### 21.3 Plugin Constraints

| ID | Constraint |
|---|---|
| PL-001 | Plugins SHALL NOT import or access internal Sentinel Web modules |
| PL-002 | Plugins SHALL NOT write to the Sentinel Web database directly |
| PL-003 | Plugins SHALL NOT use blocking I/O in the analyze() call |
| PL-004 | Plugins SHALL declare their compatible Sentinel Web version |
| PL-005 | Plugins SHALL be isolated in subprocesses (executed via multiprocessing) |
| PL-006 | Plugins SHALL return findings only — they cannot modify documents |

### 21.4 Plugin Discovery

Plugins are discovered by scanning one or more directories specified in configuration. Each plugin is a Python file or package. Discovery SHALL:

1. Scan configured `plugin_dirs`
2. Import each `.py` file or package
3. Look for a class inheriting from `PluginBase`
4. Call `initialize()` and `metadata()`
5. Register the plugin if metadata passes validation
6. Log and skip plugins that fail validation

---

## 22. Storage

### 22.1 Version 1 Backend: SQLite

- All data SHALL be stored in a single SQLite database file
- Database path SHALL be configurable (default: `sentinel_web.db`)
- WAL mode SHALL be enabled for concurrent read access
- Foreign keys SHALL be enforced
- All transactions SHALL use explicit BEGIN/COMMIT/ROLLBACK

### 22.2 Future Backends

PostgreSQL and MySQL support are deferred to v2. The storage interface SHALL be abstracted behind a `StorageBackend` protocol to allow alternative implementations without modifying other modules.

```python
class StorageBackend(Protocol):
    def connect(self) -> None: ...
    def close(self) -> None: ...
    def insert_page(self, page: Page) -> int: ...
    def get_page_by_url(self, url: str) -> Optional[Page]: ...
    # ...
```

### 22.3 Data Retention

The system SHALL NOT automatically delete or evict data. The user is responsible for managing disk space.

---

## 23. Search

### 23.1 Search Index

- Full-text search uses Whoosh, a pure-Python search library
- Index directory SHALL be configurable (default: `search_index`)
- Index SHALL include fields: url, title, description, content (visible text)
- Index SHALL be updated incrementally as pages are crawled
- Index SHALL use the `whoosh.fields.Schema` with `unique=True` on URL field

### 23.2 Query Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Free-text search | Yes | Tokenized, stemmed |
| Phrase search | Yes | Quoted strings |
| Field-scoped search | Yes | `field:term` syntax |
| Fuzzy search | Yes | `term~` syntax |
| Boolean operators | Yes | AND, OR, NOT |
| Result ranking | Yes | TF-IDF scoring |
| Faceted search | No | Deferred to v2 |
| Geo search | No | Out of scope |

---

## 24. Link Analysis

### 24.1 Internal Link Analysis

- SHALL classify links as "internal" if domain matches the seed domain
- SHALL count inbound links per page
- SHALL detect orphan pages (zero inbound internal links)
- SHALL detect broken links (HTTP 4xx/5xx when checked)

### 24.2 External Link Analysis

- SHALL classify links as "external" if domain differs from seed domain
- SHALL count outbound external links per page
- SHALL detect excessive outbound links (>50 per page)
- SHALL compute external domain frequency distribution
- SHALL detect duplicate anchor text across external links

### 24.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| LA-AC-01 | Given a page with 10 internal and 5 external links, LinkAnalyzer returns 15 Link objects with correct link_type |
| LA-AC-02 | Given a site with 3 pages where page B has no inbound links, LinkAnalyzer identifies page B as orphan |
| LA-AC-03 | Given a page with "click here" repeated 10 times in external links, LinkAnalyzer generates a duplicate_anchor_text finding |

---

## 25. Backlink Analysis

### 25.1 Scope

- Backlink analysis operates on **imported datasets only**
- System SHALL NOT autonomously discover backlinks on the public internet
- Supported import formats: CSV, JSON
- Imported backlinks SHALL be stored in a `backlinks` table

### 25.2 Imported Dataset Requirements

```csv
source_domain,target_url,anchor_text,first_seen
example.com,https://target.com/page,click here,2024-01-01
```

| Field | Type | Description |
|---|---|---|
| source_domain | TEXT | Domain hosting the backlink |
| target_url | TEXT | URL being linked to |
| anchor_text | TEXT | Visible anchor text |
| first_seen | TEXT | ISO 8601 date of first observation |

### 25.3 Analysis Operations

- Count backlinks per target URL
- Display backlink anchor text distribution
- Identify new backlinks since last import
- Correlate backlink increases with page changes

---

## 26. SEO Detection

### 26.1 Detection Rules

| Rule | Trigger | Severity | Evidence |
|---|---|---|---|
| Missing title | `<title>` tag absent or empty | high | URL |
| Missing description | `<meta name="description">` absent or empty | medium | URL |
| Keyword stuffing | Any 4+ char word appears >15x in visible text | medium | Top 5 keywords with counts |
| Hidden text | `display:none`, `style="opacity:0"`, `hidden` attribute | high | CSS/HTML excerpts |
| Hidden links | `<a>` inside hidden container or styled invisible | high | Link + containing element |
| Spam anchor text | Anchor text contains known spam keywords | medium | Matching anchor texts |
| Duplicate content | Same DOM hash across multiple URLs | high | URLs with matching hashes |
| Missing viewport | No `<meta name="viewport">` | info | URL |

### 26.2 Acceptance Criteria

| ID | Criterion |
|---|---|
| SEO-AC-01 | Given HTML with no `<title>` tag, SEOAnalyzer returns a finding with type "missing_title" |
| SEO-AC-02 | Given HTML with 50 occurrences of "cheap", SEOAnalyzer returns a finding with type "keyword_stuffing" |
| SEO-AC-03 | Given HTML with `<div style="display:none">hidden text</div>`, SEOAnalyzer returns a finding with type "hidden_content" |
| SEO-AC-04 | Given HTML with `<a>buy now</a>`, SEOAnalyzer returns a finding with type "spam_anchor_text" |

---

## 27. Security Detection

### 27.1 Detection Rules

| Rule | Trigger | Severity | Evidence |
|---|---|---|---|
| Obfuscated JS | `\x` escapes, `fromCharCode`, `atob()`, `escape()` | high | Script source/line |
| Base64 in HTML | Base64 string >40 chars decoded to executable JS | medium | Decoded preview |
| Hidden iframe | `width=0`, `height=0`, `display:none` | high | Iframe HTML |
| Suspicious redirect | `document.location`, `window.location`, `top.location` | medium | Script content |
| Suspicious inline events | `onload`, `onerror`, `onclick` with JS URLs | medium | Element HTML |
| Mixed content | HTTPS page loads HTTP resources | medium | Resource URL |

### 27.2 Acceptance Criteria

| ID | Criterion |
|---|---|
| SEC-AC-01 | Given HTML with `<script>eval(atob('cGFzc3dvcmQ='))</script>`, SecurityAnalyzer returns findings for obfuscation AND base64 |
| SEC-AC-02 | Given HTML with `<iframe style="width:0;height:0">`, SecurityAnalyzer returns a finding with type "hidden_iframe" |
| SEC-AC-03 | Given HTML with `<script>document.location='http://evil.com'</script>`, SecurityAnalyzer returns a finding with type "suspicious_inline_script" |

---

## 28. Historical Analysis

### 28.1 Comparison Rules

Historical analysis SHALL compare the current Page against the most recent previous Snapshot for the same normalized_url.

| Check | Comparison | Severity |
|---|---|---|
| Content hash | page_hash vs snapshot.content_hash | medium |
| DOM hash | dom_hash vs snapshot.dom_hash | medium |
| Title | title text exact match | info |
| HTTP status | status code exact match | high if >=400, low otherwise |
| Link count | count difference | info |

### 28.2 First Session Behavior

If no previous snapshot exists, historical analysis SHALL produce zero findings for that page.

### 28.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| HA-AC-01 | Given a page with a previous snapshot where content_hash differs, HistoricalAnalyzer returns a "content_divergence" finding |
| HA-AC-02 | Given a page with no previous snapshot, HistoricalAnalyzer returns zero findings |
| HA-AC-03 | Given a page where HTTP status changed from 200 to 404, HistoricalAnalyzer returns a "status_change" finding with severity "high" |

---

## 29. Risk Scoring

### 29.1 Score Calculation

```
severity_weights = {
    "critical": 10,
    "high":     5,
    "medium":   3,
    "low":      1,
    "info":     0,
}

raw_score = sum(severity_weights[f.severity] for f in findings)
max_score = total_pages * 10
risk_score = min((raw_score / max_score) * 100, 100)  if max_score > 0 else 0
```

### 29.2 Score Interpretation

| Range | Label | Description |
|---|---|---|
| 0 | None | No issues detected |
| 0.1 - 25.0 | Low | Minor issues, routine review |
| 25.1 - 50.0 | Medium | Notable issues requiring attention |
| 50.1 - 75.0 | High | Significant issues, remediation recommended |
| 75.1 - 100.0 | Critical | Immediate action required |

### 29.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| RS-AC-01 | Given 100 pages and 5 high-severity findings, risk_score = (5*5)/(100*10)*100 = 2.5 |
| RS-AC-02 | Given 0 findings across any number of pages, risk_score = 0.0 |
| RS-AC-03 | Given 1 critical finding on 1 page, risk_score = (1*10)/(1*10)*100 = 100.0 |

---

## 30. Reporting

### 30.1 Report Structure

Every report SHALL contain these sections in order:

1. **Header**: Report title, generation timestamp, target URL
2. **Executive Summary**: 2-3 sentence summary with risk score
3. **Risk Score**: Visual score with severity label
4. **Statistics**: Total pages, findings, errors, findings by severity
5. **Findings**: Sorted by severity (descending), grouped by analyzer
6. **Evidence**: Supporting technical details for each finding
7. **Recommendations**: Remediation guidance grouped by type
8. **Timeline**: Session start, end, duration
9. **Configuration**: Snapshot of active configuration

### 30.2 Output Formats

| Format | Renderer | File Extension |
|---|---|---|
| HTML | Jinja2 template | .html |
| JSON | json.dumps() | .json |
| Markdown | String template | .md |

### 30.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| RP-AC-01 | HTML report SHALL be valid HTML5 and render in a browser |
| RP-AC-02 | JSON report SHALL be valid JSON (json.loads succeeds) |
| RP-AC-03 | Markdown report SHALL render correctly on GitHub |
| RP-AC-04 | All three formats SHALL contain the same findings (same count, same content) |
| RP-AC-05 | HTML report SHALL NOT contain unescaped HTML in finding text fields (XSS prevention) |
| RP-AC-06 | Reports SHALL be written to configurable output directory |

---

## 31. CLI Specification

### 31.1 Command Structure

```
sentinel [command] [options]
```

### 31.2 Commands

#### `crawl`

Crawl a website and run analysis.

```
sentinel crawl <url> [options]

Options:
  --config PATH              Configuration file path
  --depth NUM                Max crawl depth (default: 3)
  --workers NUM              Concurrent requests (default: 5)
  --timeout SECONDS          Request timeout (default: 30)
  --retries NUM              Max retries (default: 3)
  --user-agent TEXT          User-Agent string
  --output-dir PATH          Report output directory
  --formats LIST             Output formats (html,json,markdown)
  --db PATH                  Database path
  --resume                   Resume previous incomplete crawl
  --no-robots                Ignore robots.txt
  --cookie KEY=VALUE         Cookie to include (repeatable)
  --auth USER:PASS           HTTP Basic auth
  --bearer TOKEN             Bearer token auth
  --same-domain              Stay within seed domain (default: true)
  --max-pages NUM            Maximum pages to crawl
```

#### `crawl-file`

Crawl URLs from a file (one URL per line).

```
sentinel crawl-file <path> [options]
```

#### `search`

Search the local index.

```
sentinel search <query> [options]

Options:
  --db PATH     Database path
  --limit NUM   Max results (default: 20)
```

#### `report`

Generate a report from an existing session.

```
sentinel report <session-id> [options]

Options:
  --config PATH    Configuration file path
  --output-dir PATH  Report output directory
  --formats LIST   Output formats (html,json,markdown)
```

#### `sessions`

List all sessions.

```
sentinel sessions [options]

Options:
  --db PATH    Database path
  --limit NUM  Max sessions (default: 20)
```

#### `version`

Print version and exit.

```
sentinel version
```

### 31.3 Exit Codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | General error |
| 2 | Configuration error |
| 3 | Network error |
| 4 | Storage error |

### 31.4 Acceptance Criteria

| ID | Criterion |
|---|---|
| CLI-AC-01 | `sentinel crawl https://example.com` completes without error and produces report files |
| CLI-AC-02 | `sentinel crawl --help` prints usage information and exits with code 0 |
| CLI-AC-03 | `sentinel version` prints a semantic version string and exits with code 0 |
| CLI-AC-04 | `sentinel search "test"` returns results from the local index |
| CLI-AC-05 | `sentinel crawl` with an unreachable URL exits with code 3 |

---

## 32. REST API (Future)

Deferred to v2. This section documents the planned interface for future reference.

### 32.1 Planned Endpoints

| Method | Path | Description |
|---|---|---|
| POST | /api/v1/crawl | Start a new crawl |
| GET | /api/v1/crawl/{id} | Get crawl status |
| GET | /api/v1/sessions | List sessions |
| GET | /api/v1/sessions/{id} | Get session details |
| GET | /api/v1/sessions/{id}/findings | Get findings for session |
| GET | /api/v1/sessions/{id}/reports/{format} | Get report by format |
| GET | /api/v1/search?q={query} | Full-text search |
| GET | /api/v1/graph/site | Export site graph |

---

## 33. Configuration

### 33.1 Configuration Format

Configuration SHALL be YAML. Default path: `sentinel_web.yaml` in the current working directory.

### 33.2 Configuration Schema

```yaml
# Sentinel Web Configuration

# Crawler settings
workers: 5                          # 1-50
timeout: 30                         # seconds, 1-300
retries: 3                          # 0-10
crawl_depth: 3                      # 0-100
max_pages: 0                        # 0 = unlimited
user_agent: "SentinelWeb/0.1"
robots_policy: "comply"             # "comply" | "ignore"

# Authentication
cookies: {}                         # key: value pairs
auth: null                          # "username:password"
bearer_token: null                  # string

# Storage
db_path: "sentinel_web.db"
search_index_path: "search_index"

# Output
output_dir: "reports"
output_formats:                     # list of enabled formats
  - html
  - json
  - markdown

# Analyzers
enabled_analyzers:                  # list of enabled analyzers
  - seo
  - security
  - integrity
  - link_analysis
  - historical

# Plugins
plugin_dirs: []                     # list of plugin directories

# Crawl scope
same_domain_only: true              # stay within seed domain
allowed_domains: []                 # if empty, derive from seed
excluded_paths: []                  # regex patterns to exclude
```

### 33.3 Configuration Precedence

1. CLI flags (highest priority)
2. Configuration file
3. Built-in defaults (lowest priority)

### 33.4 Acceptance Criteria

| ID | Criterion |
|---|---|
| CF-AC-01 | Given a valid YAML config file, all values are applied correctly |
| CF-AC-02 | Given a config file with missing keys, defaults are used for missing keys |
| CF-AC-03 | Given invalid YAML, the system exits with code 2 and an error message |
| CF-AC-04 | CLI flags override corresponding config file values |

---

## 34. Logging

### 34.1 Log Levels

Standard Python logging levels SHALL be used:

| Level | Purpose |
|---|---|
| DEBUG | Detailed diagnostic information |
| INFO | Normal operational messages (crawl start/stop, page count milestones) |
| WARNING | Unexpected but recoverable conditions (retries, robots.txt failures) |
| ERROR | Unrecoverable errors (storage failures, plugin crashes) |
| CRITICAL | System cannot continue (database corruption, disk full) |

### 34.2 Log Format

```
2026-07-21 14:30:00,123 [INFO] [crawler] Crawling https://example.com/page (depth=2)
2026-07-21 14:30:01,456 [WARNING] [crawler] Retry 2/3 for https://example.com/page: HTTP 503
2026-07-21 14:30:02,789 [ERROR] [analyzer] Plugin 'custom_analyzer' failed: KeyError 'title'
```

### 34.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| LG-AC-01 | Log output includes timestamp, level, module name, and message |
| LG-AC-02 | Sensitive data (cookies, tokens, passwords) SHALL NOT appear in log output |
| LG-AC-03 | Log level SHALL be configurable via CLI flag `--log-level` and config file |

---

## 35. Error Handling

### 35.1 Error Categories

| Category | Behavior | Examples |
|---|---|---|
| Network | Retry, then skip URL | DNS failure, connection refused, timeout |
| HTTP 4xx | Skip URL, log warning | 403 Forbidden, 404 Not Found |
| HTTP 5xx | Retry, then skip URL | 500 Internal Server Error, 503 Service Unavailable |
| Parse | Log warning, store partial Page | Malformed HTML, encoding errors |
| Storage | Abort pipeline, propagate | Disk full, permission denied, database locked |
| Analyzer | Log error, continue to next analyzer | Plugin exception, division by zero |
| Config | Exit before crawl starts | Invalid YAML, missing required field |

### 35.2 Error Recovery

- Crawler SHALL persist the URL queue to disk every N URLs (configurable, default 100)
- On resume, crawler SHALL reload the persisted queue
- Partial data from a failed page SHALL be preserved (Page with error field set)
- Incomplete sessions SHALL be queryable and reportable

### 35.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| EH-AC-01 | When a page returns HTTP 503 repeatedly, the URL is skipped and not retried after retries exhausted |
| EH-AC-02 | When an analyzer raises an exception, the pipeline continues with remaining analyzers |
| EH-AC-03 | When storage write fails, the pipeline aborts with a descriptive error message |
| EH-AC-04 | After interruption, `--resume` continues from the last persisted queue state |

---

## 36. Security Model

### 36.1 Principles

1. **Passive by Default**: The system SHALL NOT send any data to target websites beyond standard HTTP GET requests. No POST, PUT, DELETE, or PATCH.
2. **No Code Execution**: The system SHALL NOT execute any code obtained from crawled websites, including JavaScript, HTML, CSS, or WebAssembly.
3. **Output Sanitization**: All report templates SHALL escape HTML entities to prevent XSS.
4. **Input Validation**: All external inputs (URLs, config values, file paths, import datasets) SHALL be validated before processing.
5. **Plugin Isolation**: Plugins SHALL execute in subprocesses with serialized I/O.

### 36.2 Threat Model

| Threat | Mitigation | Severity |
|---|---|---|
| Malicious seed URL (javascript: URI) | URL scheme validation in normalizer | medium |
| XSS via finding evidence text | HTML escaping in report templates | medium |
| Plugin executes arbitrary code | Subprocess isolation | high |
| Path traversal in config | Path validation and sanitization | high |
| SQL injection via imported data | Parameterized queries (SQLite) | medium |
| DOM-based attack via saved HTML | Never re-display raw HTML without sanitization | medium |

### 36.3 Acceptance Criteria

| ID | Criterion |
|---|---|
| SM-AC-01 | Given a seed URL with scheme other than http/https, the URL is rejected |
| SM-AC-02 | Given a finding with evidence containing `<script>alert(1)</script>`, the HTML report renders the text literally (no script execution) |
| SM-AC-03 | Given a plugin that attempts to read the database file, subprocess isolation prevents access |
| SM-AC-04 | Given a config path `../../etc/passwd`, the system validates and rejects the path |

---

## 37. Performance Requirements

| ID | Requirement | Target |
|---|---|---|
| PERF-001 | Crawl throughput SHALL be at least 5 pages/second on a single origin domain | 5 pages/s sustained |
| PERF-002 | RAM usage SHALL NOT exceed 500MB during 10K page crawl | 500 MB RSS |
| PERF-003 | Disk usage for 10K pages SHALL NOT exceed 500 MB (excluding raw content) | 500 MB |
| PERF-004 | Report generation for 10K pages, 1K findings SHALL complete within 30 seconds | 30s wall time |
| PERF-005 | Full-text search query SHALL return results within 500ms on 10K documents | 500ms P95 |

---

## 38. Scalability Requirements

| ID | Requirement |
|---|---|
| SCALE-001 | System SHALL support crawling multi-site projects (100+ seed URLs) in a single session |
| SCALE-002 | System SHALL support databases with 1M+ page records (single node, SQLite) |
| SCALE-003 | System SHALL NOT degrade in analysis accuracy as dataset grows |

Distributed crawling, sharded storage, and horizontal scaling are out of scope for v1.

---

## 39. Reliability Requirements

| ID | Requirement |
|---|---|
| REL-001 | System SHALL survive unexpected termination and resume on next invocation with `--resume` |
| REL-002 | System SHALL handle malformed HTML without crashing (lenient parsing) |
| REL-003 | System SHALL handle network timeouts and retries gracefully |
| REL-004 | System SHALL validate configuration at startup and reject invalid configurations before crawl begins |

---

## 40. Testing Requirements

### 40.1 Test Types

| Type | Scope | Tool |
|---|---|---|
| Unit tests | Individual classes and methods | pytest |
| Integration tests | Pipeline stages (Crawler+Parser, Indexer+Analyzer) | pytest |
| Parser regression tests | Known-good and known-malformed HTML samples | pytest + fixtures |
| Performance tests | Throughput, memory, latency benchmarks | pytest-benchmark |
| Malformed HTML tests | Edge cases: unclosed tags, encoding errors, null bytes | pytest + fixtures |

### 40.2 Coverage Requirements

| Module | Line Coverage Target |
|---|---|
| Parser | >= 95% |
| Analyzer | >= 90% |
| Reporter | >= 85% |
| Crawler | >= 80% |
| Indexer | >= 80% |
| Graph Engine | >= 70% |
| Plugin System | >= 70% |

### 40.3 Test Fixtures

The test suite SHALL include:

- `tests/fixtures/valid.html` — Standard HTML5 document
- `tests/fixtures/malformed.html` — Missing closing tags, nested errors
- `tests/fixtures/seo_spam.html` — Keyword stuffing, hidden content, spam anchors
- `tests/fixtures/security_obfuscated.html` — Obfuscated JS, hidden iframes, base64 payloads
- `tests/fixtures/empty.html` — Minimal empty HTML

### 40.4 Acceptance Criteria

| ID | Criterion |
|---|---|
| TST-AC-01 | All unit tests pass on Linux, Windows, and macOS |
| TST-AC-02 | Parser correctly extracts title from valid.html |
| TST-AC-03 | Parser does not raise exceptions on malformed.html |
| TST-AC-04 | SEO analyzer detects keyword stuffing in seo_spam.html |
| TST-AC-05 | Security analyzer detects obfuscation in security_obfuscated.html |

---

## 41. Acceptance Criteria

### 41.1 System-Level Acceptance Criteria

| ID | Criterion | Module(s) |
|---|---|---|
| SYS-AC-01 | `sentinel crawl https://example.com` produces HTML, JSON, and Markdown reports in the output directory | All |
| SYS-AC-02 | Reports contain a risk score, findings with evidence, and recommendations | Reporter, Analyzer |
| SYS-AC-03 | Second crawl of the same URL with `--resume` skips already-crawled pages | Crawler, Indexer |
| SYS-AC-04 | Integration with an SEO-spam test site produces expected finding types | Analyzer |
| SYS-AC-05 | All tests pass with `pytest` on all supported platforms | All |
| SYS-AC-06 | Documentation is complete and covers all CLI commands and configuration options | All |
| SYS-AC-07 | No critical (severity 1) defects in the issue tracker | All |

---

## 42. Definition of Done

### 42.1 v1 Completion Criteria

**Crawler**:
- Crawls websites from one or more seed URLs using HTTP/HTTPS
- Supports incremental crawling and resume
- Deduplicates URLs correctly based on normalized form
- Respects robots.txt (when configured)
- Handles network errors with retry logic

**Parser**:
- Extracts title, description, metadata, links, scripts, images, and visible text
- Handles valid and malformed HTML without exceptions
- Computes DOM and content hashes correctly

**Indexer**:
- Persists all data objects to SQLite with transactional integrity
- Builds and maintains a Whoosh full-text search index
- Maintains snapshots and version history per URL

**Analyzer**:
- Implements SEO, Security, Integrity, Link Analysis, and Historical detection modules
- Produces deterministic findings with evidence strings
- Respects enabled_analyzers configuration

**Reporter**:
- Generates HTML, JSON, and Markdown reports
- Reports include risk scores, findings with evidence, statistics, and recommendations
- HTML output is valid and properly escaped

**Platform**:
- Runs on Linux, Windows, and macOS
- All CLI commands work as specified
- Documentation covers installation, configuration, usage, and architecture
- Test suite passes on all platforms
- No known critical defects

---

## 43. Explicit Non-Scope

The following are explicitly **not** problems Sentinel Web solves:

| Area | Why Excluded |
|---|---|
| Vulnerability scanning | Overlaps with existing tools (Nessus, OpenVAS); blurs passive mandate |
| Malware removal | Active modification violates passive principle |
| Web application firewall | Operates at network level, not analysis |
| Public search engine | Storage and indexing costs do not scale to internet size |
| Real-time monitoring | v1 is crawl-based, not streaming |
| Browser automation | Selenium/Playwright integration deferred |
| API security testing | Different domain; would require active requests |
| Social media monitoring | Structured data extraction only |
| Brand monitoring | Domain-specific; would need NLP infrastructure |
| Ad fraud detection | Requires ad network integration |
| Uptime monitoring | Different reliability requirements |

---

## 44. Risks

| ID | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| R-001 | Target website blocks crawler (rate limiting, IP ban) | High | Medium | Configurable delays, user-agent rotation, proxy support (future) |
| R-002 | SQLite contention under high concurrency | Medium | Medium | WAL mode, retry on locked |
| R-003 | Whoosh index corruption on crash | Medium | High | Periodic index commits, snapshot before write |
| R-004 | Malformed HTML causes parser to consume excessive memory | Low | High | Input size limits, streaming parser |
| R-005 | Plugin crashes main process | Low | High | Subprocess isolation |
| R-006 | Legal liability from crawling unauthorized sites | Low | Medium | Documentation disclaimers, robots.txt compliance |
| R-007 | Disk space exhaustion during large crawl | Low | Medium | Configurable max pages, disk usage warnings |

---

## 45. Future Roadmap

### v1 (Current)
Core pipeline: Crawl → Parse → Index → Analyze → Report

### v2 (Planned)
- PostgreSQL and MySQL storage backends
- REST API
- Browser rendering (Playwright/Selenium integration)
- Distributed crawling (Redis-backed queue, multiple workers)
- Real-time monitoring mode
- User authentication and multi-tenant support
- Web UI dashboard
- Machine learning anomaly detection assistants

### v3 (Exploratory)
- Federated crawl coordination
- Cloud storage adapters (S3, GCS, Azure Blob)
- CI/CD integration (GitHub Actions plugin)
- Automated backlink discovery (limited scope)
- Crawl schedule management (cron integration)

---

## 46. Glossary

| Term | Definition |
|---|---|
| Analyzer | A module that examines a Page and produces Findings |
| Backlink | A link from an external website to the target website |
| Crawl Depth | Number of link hops from the seed URL |
| Document | A parsed Page object with extracted metadata |
| DOM Hash | SHA-256 hash of the raw HTML DOM |
| Finding | A single anomaly or observation produced by an Analyzer |
| Graph Engine | Module that constructs and queries link/resource/domain relationships |
| Incremental Crawl | A crawl that reuses data from previous sessions to avoid redundant work |
| Indexer | Module responsible for persistence and search indexing |
| Normalized URL | A URL that has been canonicalized by removing fragments, sorting params, etc. |
| Page Hash | SHA-256 hash of (title + description + visible text content) |
| Parser | Module that converts raw HTML into structured Document objects |
| Passive Analysis | Analysis that does not modify or exploit the target system |
| Plugin | A third-party component that implements the PluginBase interface |
| Reporter | Module that generates human-readable and machine-readable reports |
| Seed URL | The initial URL(s) provided to start a crawl |
| Session | A single crawl-and-analysis run, associated with one Website |
| Snapshot | A point-in-time record of a Page's state |
| Risk Score | A numeric value (0-100) representing overall severity of findings |

---

*End of SRS Document*
