# System Architecture Document (SAD)

## Sentinel Web
### Enterprise Website Intelligence & Integrity Monitoring Platform

> **Enterprise Architecture Amendment (v2.0, authoritative):** Sentinel Web now
> targets PostgreSQL-first, tenant-aware distributed deployments. SQLite remains a
> supported offline adapter. Where legacy sections below describe a single-process,
> SQLite-only design or defer FastAPI, Redis, workers, S3, OIDC, or observability,
> this amendment and the enterprise architecture section at the end of the document
> take precedence. Domain pipeline and analyzer requirements remain applicable.

| Field | Value |
|---|---|
| Document ID | SAD-SENTINEL-001 |
| Version | 1.0 |
| Status | Final |
| Classification | Internal Engineering |
| Author | Architecture Team |
| Based on | SRS-SENTINEL-001 v0.1 |

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Detailed Component Design](#2-detailed-component-design)
3. [Database Schema](#3-database-schema)
4. [Data Flow](#4-data-flow)
5. [Third-Party Integrations](#5-third-party-integrations)

---

## 1. Architecture Overview

### 1.1 Architectural Style

Sentinel Web adopts a **Pipes-and-Filters** architectural pattern (pipeline architecture). Each processing stage — Crawler, Parser, Indexer, Analyzer, Reporter — is an independent filter connected by well-defined data contracts.

**Rationale:**
- **Testability**: Each stage can be unit-tested in isolation with mock inputs
- **Replaceability**: Any stage can be swapped (e.g., SQLite → PostgreSQL) without modifying adjacent stages
- **Extensibility**: New analyzers or reporters can be added as new filters in the pipeline
- **Determinism**: Sequential, non-branching flow guarantees reproducibility — the same input always produces the same output
- **Single-process constraint**: The pipeline is sequential within a single Python process; concurrency exists within stages (Crawler's async workers) but not across stage boundaries

### 1.2 High-Level Component Diagram

```
+--------------------------------------------------------------------------+
|                           SENTINEL WEB SYSTEM                             |
|                                                                           |
|  +--------+    +--------+    +---------+    +----------+    +----------+  |
|  |        |    |        |    |         |    |          |    |          |  |
|  | SEED   |--->|CRAWLER |--->| PARSER  |--->| INDEXER  |--->| ANALYZER |  |
|  | URLs   |    |        |    |         |    |          |    |          |  |
|  |        |    +--------+    +---------+    +----------+    +----------+  |
|  +--------+         |              |               |               |      |
|                     v              v               v               v      |
|              +-----------+  +---------+   +-----------+   +-----------+  |
|              | robots.txt|  | lxml/   |   |  SQLite   |   | SEO       |  |
|              | handler   |  | BS4     |   |  Whoosh   |   | Security  |  |
|              +-----------+  +---------+   +-----------+   | Integrity |  |
|                     |              |               |       | Historical|  |
|                     v              v               v       | Link      |  |
|              +-----------+  +---------+   +-----------+   | Plugin    |  |
|              | httpx     |  | Hash    |   | Snapshots |   +-----------+  |
|              | async     |  | SHA-256 |   | Migrations|          |       |
|              +-----------+  +---------+   +-----------+          v       |
|                                                            +----------+  |
|                                                            | REPORTER |  |
|                                                            | HTML/JSON|  |
|                                                            | Markdown |  |
|                                                            +----------+  |
|                                                                 |        |
|  +----------------+    +------------------+                     |        |
|  | GRAPH ENGINE   |    | PLUGIN SYSTEM    |                     v        |
|  | Site/Resource/ |    | Discovery,       |              +----------+    |
|  | Domain/Link    |    | Isolation,       |              | REPORTS  |    |
|  | Graphs         |    | Lifecycle        |              | .html    |    |
|  +----------------+    +------------------+              | .json    |    |
|         |                      |                         | .md      |    |
|         v                      v                         +----------+    |
|  +------------------------------------------------------------------+    |
|  |                         CLI (argparse)                            |    |
|  |  crawl | crawl-file | search | report | sessions | version        |    |
|  +------------------------------------------------------------------+    |
|                                                                           |
|  +------------------------------------------------------------------+    |
|  |                    CONFIGURATION LAYER                            |    |
|  |  CLI flags > YAML config file > Built-in defaults                 |    |
|  +------------------------------------------------------------------+    |
+--------------------------------------------------------------------------+
```

### 1.3 Module Dependency Map

| Module | Depends On | Depended By |
|---|---|---|
| Crawler | httpx, urlparse (stdlib) | CLI |
| Parser | beautifulsoup4, lxml | Crawler (via pipeline) |
| Indexer | sqlite3 (stdlib), whoosh | Parser (via pipeline), Graph Engine |
| Analyzer | None (pure computation) | Indexer (via pipeline) |
| Reporter | jinja2 | Analyzer (via pipeline) |
| Graph Engine | Indexer (reads Link/Resource tables) | Analyzer, Plugin System |
| Plugin System | multiprocessing (stdlib) | Analyzer |
| CLI | argparse (stdlib), all modules | User |

**Key constraint:** Modules SHALL NOT depend on internal implementation details of other modules. Communication is through serialized data objects only.

### 1.4 Architectural Principles

| # | Principle | Enforcement Mechanism |
|---|---|---|
| 1 | **Pipeline Isolation** | Each stage reads from predecessor's output queue. No stage calls another stage's internal methods. Enforced by interface contracts (Protocol classes). |
| 2 | **Deterministic Processing** | All analyzers are pure functions: same input + same config → same output. No random number generators, no external API calls during analysis. |
| 3 | **Fail-Stop on Invariant Violation** | If a stage receives malformed input that violates its contract, it raises an exception rather than silently degrading. The pipeline operator (CLI) decides whether to abort or skip. |
| 4 | **No Shared Mutable State** | Concurrency is handled within stages (Crawler's async workers). Stages communicate via serialized dataclass objects passed by value. No global variables. |

---

## 2. Detailed Component Design

### 2.1 Crawler Module

**Responsibility:** Fetch web pages via HTTP/HTTPS, normalize URLs, manage concurrency, respect robots.txt, and feed raw responses to the Parser.

**Input:** Seed URL(s) + configuration dictionary
**Output:** Stream of `(url, http_status, headers, content, error)` tuples

#### Internal Components

```
+--------------------------------------------------+
|                   CRAWLER                         |
|                                                   |
|  +-------------+    +-------------------+         |
|  | URL         |    | Scheduler /       |         |
|  | Normalizer  |--->| Deduplicator      |         |
|  +-------------+    | (in-memory set +  |         |
|                     |  async queue)     |         |
|                     +-------------------+         |
|                            |                      |
|                            v                      |
|  +-------------+    +-------------------+         |
|  | Robots.txt  |<---| HTTP Client       |         |
|  | Handler     |    | (httpx.AsyncClient|         |
|  | (cached,    |    |  with semaphore)  |         |
|  |  1hr TTL)   |    +-------------------+         |
|  +-------------+           |                      |
|                     +------+-------+              |
|                     |              |              |
|                     v              v              |
|              +-----------+  +-----------+        |
|              | Auth       |  | Retry     |        |
|              | Handler    |  | Logic     |        |
|              | (Cookie,   |  | (429/502/ |        |
|              |  Basic,    |  |  503/504) |        |
|              |  Bearer)   |  +-----------+        |
|              +-----------+                        |
+--------------------------------------------------+
```

#### Scheduler State Machine

```
                    +-----------+
                    |INITIALIZED|<---- seeds added
                    +-----+-----+
                          |
                    crawl() called
                          |
                          v
          +-------+    +--------+    url dequeued    +----------+
   retry  | ERROR |<---|RUNNING |------------------>| FETCHING |
   avail  +---+---+    +---+----+                   +-----+----+
              ^              ^                            |
              |              |                     response received
   retries    |              |                            v
   exhausted  |              |                       +---------+
              |     urls enqueued                    | PARSING |
              |              ^                       +----+----+
              |              |                            |
              v              |                     urls extracted
          +-----------+      |                            v
          | SCHEDULING|------+                   +-------------+
          +-----------+                          |  DRAINING   |
                                                 | (queue empty|
                                                 |  no pending)|
                                                 +------+------+
                                                        |
                                                        v
                                                 +------------+
                                                 | COMPLETED  |
                                                 +------------+

   Any state ---- stop() called ----> +----------+
                                      | STOPPED  |
                                      +----------+
```

#### Key Design Decisions

| Decision | Rationale |
|---|---|
| **httpx** over requests | Native async support enables concurrent crawling without threading overhead; HTTP/2 support |
| **Async semaphore** for concurrency | Bounds concurrent connections without thread-pool complexity; `asyncio.Semaphore(N)` where N = workers |
| **In-memory dedup set** | O(1) lookup for normalized URLs within session; avoids SQLite round-trip per URL scheduling decision |
| **URL normalization 9-step pipeline** | Guarantees `https://EXAMPLE.com:443/` and `http://example.com` are treated as same URL; prevents crawl loops |
| **robots.txt cached 1 hour** | Avoids re-fetch per request; TTL balances freshness against politeness overhead |

#### Interface Contract

```python
class Crawler:
    def __init__(self, config: dict): ...
    async def crawl(self, seed_urls: list[str]) -> AsyncIterator[CrawlResult]: ...
```

---

### 2.2 Parser Module

**Responsibility:** Parse raw HTML into structured `Page`, `Link[]`, and `Resource[]` objects. Extract metadata, compute hashes, and detect hidden elements.

**Input:** `CrawlResult` tuple: `(url, http_status, headers, content, error)`
**Output:** `(Page, list[Link], list[Resource])` triple

#### Parsing Pipeline

```
Raw HTML
   |
   v
+------------------+
| lxml/BS4 Parser  |  (lenient mode, recover=True)
+------------------+
   |
   +---> Extract <title>
   +---> Extract <meta name="description">
   +---> Extract all <meta> tags (name, property)
   +---> Extract visible text (strip script, style, noscript, meta, link)
   +---> Extract <a href> links (anchor text, rel attributes) --> Link[]
   +---> Extract <script> (inline content + src URLs)           --> Resource[]
   +---> Extract <img> (src, alt)                                --> Resource[]
   +---> Extract <link rel="stylesheet">                         --> Resource[]
   +---> Extract <script type="application/ld+json">             --> structured data
   +---> Extract hidden elements (display:none, visibility:hidden, opacity:0)
   |
   v
+------------------+
| URL Normalizer   |  (resolve relative URLs to absolute)
+------------------+
   |
   v
+------------------+
| Hash Computer    |
|  dom_hash  = SHA-256(raw HTML)
|  page_hash = SHA-256(title + description + visible_text)
+------------------+
   |
   v
Page(id=None, url=..., normalized_url=..., title=..., ...)
Link[]  (source_page_id set by Indexer)
Resource[]  (page_id set by Indexer)
```

#### Hash Strategy

- **dom_hash (SHA-256 of raw HTML):** Changes if ANY byte in the HTML changes — including whitespace reformatting, CSS class renames, or CDN URL cache busters. Used for strict integrity checks.
- **page_hash (SHA-256 of title + description + visible_text):** Changes only if user-visible content changes. Survives HTML refactoring, CSS framework upgrades, and whitespace normalization. Used for content change detection.

#### Hidden Content Detection

```python
HIDDEN_PATTERNS = [
    'display:none',
    'display: none',
    'visibility:hidden',
    'visibility: hidden',
    'opacity:0',
    'opacity: 0',
    'hidden=""',
    'hidden="hidden"',
    'aria-hidden="true"',
]
```
Elements matching these patterns are flagged but still extracted — their text content feeds into the SEO analyzer's hidden_content detection rule.

#### Interface Contract

```python
class Parser:
    def __init__(self, config: dict): ...
    def parse(self, crawl_result: CrawlResult) -> ParseResult:
        """Returns (Page, list[Link], list[Resource]) or raises ParseError."""
```

---

### 2.3 Indexer Module

**Responsibility:** Persist all data objects to SQLite, maintain Whoosh full-text search index, manage snapshots, and enforce transactional integrity.

**Input:** `ParseResult`: `(Page, list[Link], list[Resource])`
**Output:** Persisted objects with assigned IDs; discovered URLs fed back to Crawler scheduler

#### StorageBackend Protocol

```python
class StorageBackend(Protocol):
    """Abstract storage interface. v1: SQLite. v2: PostgreSQL, MySQL."""

    def connect(self) -> None: ...
    def close(self) -> None: ...
    def begin_transaction(self) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...

    def insert_page(self, page: Page) -> int: ...
    def insert_links(self, links: list[Link]) -> None: ...
    def insert_resources(self, resources: list[Resource]) -> None: ...
    def insert_snapshot(self, page_id: int, session_id: int, page: Page) -> int: ...
    def insert_finding(self, finding: Finding) -> int: ...
    def insert_report(self, report: Report) -> int: ...

    def get_page_by_url(self, url: str) -> Optional[Page]: ...
    def get_snapshots_for_page(self, page_id: int) -> list[Snapshot]: ...
    def get_findings_by_session(self, session_id: int) -> list[Finding]: ...
    def get_sessions(self, limit: int = 20) -> list[Session]: ...

    def search(self, query: str, limit: int = 20) -> list[SearchResult]: ...
    def update_search_index(self, page: Page) -> None: ...
```

#### Transactional Write Strategy

```
BEGIN TRANSACTION
  INSERT INTO pages (...) VALUES (...)
  last_page_id = last_insert_rowid()
  FOR EACH link:
    link.source_page_id = last_page_id
    INSERT INTO links (...) VALUES (...)
  FOR EACH resource:
    resource.page_id = last_page_id
    INSERT INTO resources (...) VALUES (...)
  INSERT INTO snapshots (...) VALUES (last_page_id, session_id, ...)
COMMIT
```

If any INSERT fails, the entire transaction rolls back. This guarantees no orphaned links or resources.

#### Deduplication Algorithm

```
1. Maintain in-memory set: seen_urls = set[str]
2. On each new page:
   a. If page.normalized_url in seen_urls: SKIP (already in this session)
   b. Add page.normalized_url to seen_urls
   c. Query DB: SELECT id, page_hash FROM pages WHERE normalized_url = ?
   d. If found:
      - Create new Snapshot (different session_id)
      - If page_hash differs: update page record
      - Do NOT re-insert as new page
   e. If not found:
      - INSERT page normally
      - Create first Snapshot
```

#### Whoosh Schema

```python
from whoosh.fields import Schema, TEXT, ID

schema = Schema(
    url=ID(unique=True, stored=True),
    title=TEXT(stored=True),
    description=TEXT(stored=True),
    content=TEXT(stored=True),  # visible text, max 100KB
)
```

#### Interface Contract

```python
class Indexer:
    def __init__(self, config: dict, backend: StorageBackend): ...
    def index(self, parse_result: ParseResult, session_id: int) -> list[str]:
        """Returns list of newly discovered URLs for scheduler."""
    def get_session(self, session_id: int) -> Session: ...
    def search(self, query: str, limit: int = 20) -> list[SearchResult]: ...
```

---

### 2.4 Analyzer Module

**Responsibility:** Execute enabled analysis plugins against every crawled page and produce deterministic `Finding[]` objects with evidence.

**Input:** `Page` + session context + enabled_analyzers config
**Output:** `list[Finding]`

#### Dispatcher Pattern

```
                    +-------------------+
                    | ANALYZER DISPATCH |
                    +--------+----------+
                             |
              +--------------+---------------+
              |              |               |
              v              v               v
        +---------+   +-----------+   +-----------+
        | SEO     |   | Security  |   | Integrity |
        +----+----+   +-----+-----+   +-----+-----+
             |               |               |
             |    ... other analyzers ...    |
             |               |               |
             v               v               v
        +------------------------------------------+
        |           FINDING COLLECTOR              |
        |  (collects Finding[] from all analyzers) |
        +------------------------------------------+
                             |
                             v
                    +-------------------+
                    | PERSIST TO SQLITE |
                    +-------------------+
```

#### SEO Analyzer — Detection Rules

| Rule | Trigger Mechanism | Severity |
|---|---|---|
| Missing title | `<title>` absent or empty after `.strip()` | high |
| Missing description | `<meta name="description">` absent or empty | medium |
| Keyword stuffing | For each word (len >= 4, not in stopwords): count > 15 → flag. Stopwords: the, and, that, have, for, not, with, you, this, but, his, her, they, them, from | medium |
| Hidden content | Elements matching HIDDEN_PATTERNS (see Parser §2.2) contain visible text | high |
| Hidden links | `<a>` tags inside elements matching HIDDEN_PATTERNS | high |
| Spam anchor text | Anchor text contains any from: `buy`, `cheap`, `free`, `casino`, `pills`, `viagra`, `loan`, `winner`, `jackpot`, `escort`, `adult`, `xxx`, `porn` | medium |
| Duplicate content | Two or more pages share identical `dom_hash` within session | high |
| Missing viewport | No `<meta name="viewport">` tag | info |

#### Security Analyzer — Detection Rules

| Rule | Trigger Mechanism | Severity |
|---|---|---|
| Obfuscated JS | Script content contains: `\x` hex escapes, `String.fromCharCode(`, `atob(`, `escape(`, `unescape(`, `eval(` | high |
| Base64 payload | Regex `[A-Za-z0-9+/]{40,}={0,2}` in HTML text; decode attempt yields printable chars with JS keywords | medium |
| Hidden iframe | `<iframe>` with `width="0"`, `height="0"`, or `display:none` in style | high |
| Suspicious redirect | Script content contains: `document.location`, `window.location`, `top.location`, `self.location` followed by `=` | medium |
| Suspicious inline events | HTML element with `onload=`, `onerror=`, `onclick=` containing `javascript:` or function call | medium |
| Mixed content | Page URL scheme is `https` AND any Resource URL scheme is `http` | medium |

#### Integrity Analyzer

Compares current `page_hash` and `dom_hash` against the previous Snapshot. If either differs, generates:
- `content_divergence` (severity: medium) — page_hash changed
- `dom_divergence` (severity: medium) — dom_hash changed

#### Historical Analyzer

Compares current Page against most recent previous Snapshot on the same `normalized_url`:

| Check | Comparison | Severity |
|---|---|---|
| Content hash | page_hash vs snapshot.content_hash | medium |
| DOM hash | dom_hash vs snapshot.dom_hash | medium |
| Title | title text exact match | info |
| HTTP status | status code exact match | high if >= 400 |
| Link count | count difference | info |

If no previous snapshot exists → returns `[]` (zero findings).

#### Link Analyzer

- Classifies links: `link_type = "internal"` if `urlparse(target_url).netloc == seed_domain` else `"external"`
- Orphan detection: pages with zero inbound internal links
- Broken link detection: links whose target URL returned HTTP 4xx/5xx
- Excessive external links: > 50 external links on a single page

#### Analysis Invariants (Enforced by Runtime)

1. Every analyzer receives the same Page object (read-only reference)
2. Analyzers SHALL NOT modify the Page object
3. Analyzers SHALL NOT communicate with each other
4. Analyzer failures SHALL NOT prevent other analyzers from running
5. Findings SHALL include the analyzer name for traceability

#### Interface Contract

```python
class Analyzer:
    def __init__(self, config: dict): ...
    def analyze(self, page: Page, session_context: SessionContext) -> list[Finding]: ...
```

---

### 2.5 Reporter Module

**Responsibility:** Generate human-readable and machine-readable reports from Session data, aggregated findings, and statistics.

**Input:** `session_id` + configuration
**Output:** Report files written to disk (`.html`, `.json`, `.md`)

#### Template Rendering Pipeline

```
Session data (from Indexer)
       |
       v
+------------------+
| Risk Calculator  |
| (weighted sum)   |
+------------------+
       |
       v
+------------------+
| Statistics       |
| Aggregator       |
+------------------+
       |
       +-----------+-----------+
       |           |           |
       v           v           v
+---------+  +---------+  +---------+
| HTML    |  | JSON    |  | MD      |
| jinja2  |  | json.   |  | string  |
| template|  | dumps() |  | template|
+---------+  +---------+  +---------+
       |           |           |
       v           v           v
  report.html  report.json report.md
```

#### Risk Score Algorithm

```python
SEVERITY_WEIGHTS = {
    "critical": 10,
    "high":     5,
    "medium":   3,
    "low":      1,
    "info":     0,
}

raw_score = sum(SEVERITY_WEIGHTS[finding.severity] for finding in findings)
max_possible = total_pages * 10  # each page could have 1 critical
risk_score = min((raw_score / max_possible) * 100, 100.0) if max_possible > 0 else 0.0
```

#### Risk Score Interpretation

| Range | Label | Action |
|---|---|---|
| 0 | None | No issues detected |
| 0.1–25.0 | Low | Minor issues, routine review |
| 25.1–50.0 | Medium | Notable issues requiring attention |
| 50.1–75.0 | High | Significant issues, remediation recommended |
| 75.1–100.0 | Critical | Immediate action required |

#### XSS Prevention

All finding text fields (`title`, `description`, `evidence`, `recommendation`) pass through Jinja2's auto-escaping before HTML output. Raw HTML from crawled pages is never rendered in reports.

#### Interface Contract

```python
class Reporter:
    def __init__(self, config: dict): ...
    def generate(self, session_id: int) -> dict[str, str]:
        """Returns {'html': path, 'json': path, 'markdown': path}."""
```

---

### 2.6 Graph Engine

**Responsibility:** Construct and query relationship graphs from SQLite Link and Resource tables.

**Input:** Page, Link, and Resource data (via Indexer queries)
**Output:** Graph query results, GraphML exports

#### Graph Types

```
SITE GRAPH:                    RESOURCE GRAPH:
  [Page A] ──internal──> [Page B]     [Page A] ──loads──> [script.js]
  [Page A] ──internal──> [Page C]     [Page A] ──loads──> [style.css]

DOMAIN GRAPH:                  LINK GRAPH:
  [example.com] ──links to──> [cdn.example.com]   [Page A] ──external──> [other.com/page]
  [example.com] ──links to──> [analytics.com]     [Page A] ──external──> [spam.net/resource]
```

#### Operations API

| Operation | Input | Output | SQL Derivation |
|---|---|---|---|
| `get_outbound(page_id)` | page_id | `list[(target_url, link_type)]` | `SELECT target_url, link_type FROM links WHERE source_page_id = ?` |
| `get_inbound(page_id)` | page_id | `list[source_page_id]` | `SELECT DISTINCT source_page_id FROM links WHERE target_url = (SELECT normalized_url FROM pages WHERE id = ?)` |
| `get_domain_connections(domain)` | domain_str | `set[domain]` | Extract netloc from `target_url` in links WHERE `source_page_id` belongs to `domain` |
| `get_external_domains(page_id)` | page_id | `set[domain]` | `SELECT DISTINCT target_url FROM links WHERE source_page_id = ? AND link_type = 'external'` → extract netloc |
| `export_graphml(graph_type)` | graph_type | GraphML string | Build NetworkX graph from SQL, serialize to GraphML |

**Design note:** Graphs are derived at query time from the relational tables. No materialized graph storage in v1. This avoids consistency problems between the graph and relational stores.

---

### 2.7 Plugin System

**Responsibility:** Discover, load, initialize, and isolate third-party analyzer plugins.

#### Lifecycle State Machine

```
                         filesystem scan
  [*] ──────────────────────────────> DISCOVERED
                                           |
                                     __init__ success
                                           |
                                           v
                                      LOADED
                                           |
                                     initialize() success
                                           |
                                           v
                                    INITIALIZED
                                           |
                                     metadata() ok
                                           |
                                           v
                             +--------> ACTIVE <--------+
                             |         analyze()        |
                             |            |             |
                             |     exception raised     |
                             |            v             |
                             |         ERROR ───reset()─+
                             |
                             |      disabled
                             v
                         UNLOADED ───────────────────> [*]
```

#### PluginBase Interface

```python
class PluginBase(ABC):
    @abstractmethod
    def initialize(self, config: dict) -> None:
        """Called once at startup. Raise PluginInitError on fatal misconfiguration."""

    @abstractmethod
    def analyze(self, document: dict) -> list[Finding]:
        """Analyze a single document. Return zero or more Findings.
           document = {'page': Page, 'links': list[Link], 'resources': list[Resource],
                       'session_context': SessionContext}"""

    @abstractmethod
    def metadata(self) -> dict:
        """Return: {'name': str, 'version': str, 'description': str, 'author': str,
                    'compatible_versions': list[str]}"""

    @abstractmethod
    def version(self) -> str:
        """Return semantic version string, e.g. '1.2.3'."""
```

#### Subprocess Isolation Architecture

```
+---------------------+         +---------------------------+
| MAIN PROCESS        |         | PLUGIN SUBPROCESS         |
|                     |         |                           |
| PluginManager       |  pipe   | PluginRunner              |
|   |                 |<------->|   |                       |
|   |                 |  stdin  |   |                       |
|   +-> send document |-------->|   +-> receive document    |
|   |                 |         |   |                       |
|   |                 |  stdout |   |                       |
|   +<- receive       |<--------|   +-> plugin.analyze()    |
|      findings       |         |   |                       |
|                     |         |   +-> send findings       |
+---------------------+         +---------------------------+
```

**Isolation guarantees:**
- Plugin subprocess has no access to main process memory
- Plugin cannot import `sentinel_web` internal modules
- Plugin cannot access the SQLite database (no file handle inheritance)
- Timeout: if `analyze()` does not return within 30 seconds, subprocess is killed
- Communication: JSON-serialized document in, JSON-serialized Finding[] out

#### Discovery Mechanism

1. Scan configured `plugin_dirs` (list of directory paths)
2. For each `.py` file: `importlib.import_module()`
3. For each package directory (containing `__init__.py`): import the package
4. Search for classes inheriting from `PluginBase` (using `issubclass()`)
5. For each found class:
   - Instantiate
   - Call `initialize(config)` → catch and log errors
   - Call `metadata()` → validate required fields
   - Call `version()` → check compatibility with host version
   - Register if all checks pass
6. Log discovered plugin count; warn on skipped plugins

#### Plugin Constraints

| ID | Constraint | Enforcement |
|---|---|---|
| PL-001 | SHALL NOT import `sentinel_web.*` modules | Subprocess isolation + import audit |
| PL-002 | SHALL NOT write to database | No DB connection available in subprocess |
| PL-003 | SHALL NOT use blocking I/O | 30-second timeout kills subprocess |
| PL-004 | SHALL declare compatible versions | Version check during discovery |
| PL-005 | SHALL be isolated in subprocess | `multiprocessing.Process` |
| PL-006 | SHALL return findings only | Return type validated after deserialization |

---

### 2.8 CLI Module

**Responsibility:** Parse command-line arguments, load configuration, orchestrate the full pipeline.

#### Command Structure

```
sentinel
  ├── crawl <url> [options]        # Crawl + analyze + report
  ├── crawl-file <path> [options]  # Batch crawl from URL list
  ├── search <query> [options]     # Full-text search local index
  ├── report <session-id> [options] # Regenerate report from session
  ├── sessions [options]           # List past sessions
  └── version                      # Print version
```

#### Configuration Loading Precedence

```
1. CLI flags               (--workers 10)
2. YAML config file        (sentinel_web.yaml, specified via --config or default path)
3. Built-in defaults       (defined in config/defaults.py)
```

#### Pipeline Orchestration

```
CLI.crawl(url, config)
  |
  +-> 1. Validate config (exit 2 on invalid)
  +-> 2. Create/connect StorageBackend
  +-> 3. Create Session record (website_id, started_at, config_snapshot)
  +-> 4. Instantiate pipeline:
  |      crawler = Crawler(config)
  |      parser = Parser(config)
  |      indexer = Indexer(config, backend)
  |      analyzer = Analyzer(config)
  |      reporter = Reporter(config)
  |
  +-> 5. Execute pipeline:
  |      async for crawl_result in crawler.crawl(seed_urls):
  |          parse_result = parser.parse(crawl_result)
  |          new_urls = indexer.index(parse_result, session_id)
  |          crawler.schedule(new_urls)
  |          findings = analyzer.analyze(parse_result.page, session_context)
  |          indexer.store_findings(findings)
  |
  +-> 6. Complete Session record (finished_at, pages_crawled, findings_count)
  +-> 7. Generate reports:
  |      reporter.generate(session_id) --> writes files to output_dir
  |
  +-> 8. Print summary to stdout, exit 0
```

**Error handling during pipeline:**
- Network errors → retry or skip URL, `exit 3` if seed URL fails
- Storage errors → abort pipeline, `exit 4`
- Configuration errors → exit before pipeline starts, `exit 2`
- General errors → `exit 1`

---

## 3. Database Schema

### 3.1 Entity-Relationship Diagram (ASCII)

```
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│   WEBSITES   │       │   SESSIONS   │       │    PAGES     │
├──────────────┤       ├──────────────┤       ├──────────────┤
│ PK id        │──1:N──│ PK id        │──1:N──│ PK id        │
│    url       │       │ FK website_id│       │    url       │
│    domain    │       │    started_at│       │    norm_url  │
│    started_at│       │    finished_at│      │ FK website_id│
│    finished_at│      │    pages_craw│       │ FK session_id│
│    total_pgs │       │    pages_pars│       │    title     │
│    total_err │       │    findings  │       │    desc      │
└──────────────┘       │    config    │       │    headers   │
                       └──────────────┘       │    vis_txt   │
                              │               │    dom_hash  │
                              │ 1:N           │    page_hash │
                              │               │    http_sts  │
                              v               │    cnt_type  │
                       ┌──────────────┐       │    depth     │
                       │   FINDINGS   │       │    crawled_at│
                       ├──────────────┤       │    error     │
                       │ PK id        │       └──────────────┘
                       │ FK page_id   │──1:N───┐       │
                       │ FK session_id│        │       │
                       │    analyzer  │        │       │
                       │    type      │        │  1:N  │  1:N
                       │    severity  │        │       │
                       │    title     │        v       v
                       │    desc      │  ┌──────────┐ ┌──────────┐
                       │    evidence  │  │  LINKS   │ │RESOURCES │
                       │    recommend │  ├──────────┤ ├──────────┤
                       │    location  │  │ PK id    │ │ PK id    │
                       └──────────────┘  │ FK src_pg│ │ FK page_id│
                              │          │ target   │ │ url      │
                              │          │ link_type│ │ res_type │
                              v          │ anchor   │ │ content  │
                       ┌──────────────┐  │ rel_attr │ │ size_byt │
                       │   REPORTS    │  │ broken   │ └──────────┘
                       ├──────────────┤  └──────────┘
                       │ PK id        │
                       │ FK website_id│       ┌──────────────┐
                       │ FK session_id│       │  SNAPSHOTS   │
                       │ generated_at │       ├──────────────┤
                       │ exec_summ    │       │ PK id        │
                       │ risk_score   │       │ FK page_id   │
                       │ total_pgs    │       │ FK session_id│
                       │ total_find   │       │ content_hash │
                       │ total_err    │       │ dom_hash     │
                       │ findings_by │        │ title        │
                       │ statistics   │       │ desc         │
                       │ timeline     │       │ http_sts     │
                       │ config       │       │ link_cnt     │
                       │ recommended  │       │ text_len     │
                       │ html_output  │       │ captured_at  │
                       │ json_output  │       └──────────────┘
                       │ md_output    │
                       └──────────────┘

                       ┌──────────────────┐
                       │  SCHEMA_VERSION  │
                       ├──────────────────┤
                       │ PK version       │
                       │    applied_at    │
                       │    description   │
                       └──────────────────┘
```

### 3.2 Complete DDL

```sql
-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL,        -- ISO 8601
    description TEXT
);

-- Target websites
CREATE TABLE IF NOT EXISTS websites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    domain TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    total_pages INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0
);

-- Crawl sessions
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

-- Crawled pages
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    normalized_url TEXT NOT NULL,
    website_id INTEGER NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    title TEXT,
    description TEXT,
    headers TEXT,                   -- JSON-encoded HTTP response headers
    visible_text TEXT,              -- Max 100KB
    dom_hash TEXT,                  -- SHA-256 of raw HTML
    page_hash TEXT,                 -- SHA-256 of (title + desc + visible_text)
    http_status INTEGER,
    content_type TEXT,
    depth INTEGER DEFAULT 0,
    crawled_at TEXT,                -- ISO 8601
    error TEXT
);

-- Indexes for pages
CREATE INDEX IF NOT EXISTS idx_pages_normalized_url ON pages(normalized_url);
CREATE INDEX IF NOT EXISTS idx_pages_session_id ON pages(session_id);
CREATE INDEX IF NOT EXISTS idx_pages_dom_hash ON pages(dom_hash);
CREATE INDEX IF NOT EXISTS idx_pages_page_hash ON pages(page_hash);

-- Hyperlinks discovered on pages
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    target_url TEXT NOT NULL,
    link_type TEXT DEFAULT 'external', -- "internal" | "external"
    anchor_text TEXT,
    rel_attributes TEXT,
    is_broken INTEGER DEFAULT 0       -- 0 = unknown, 1 = confirmed broken
);

CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_page_id);
CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_url);

-- Non-HTML resources referenced by pages
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    resource_type TEXT NOT NULL,    -- "script" | "style" | "image"
    content TEXT,                   -- Inline content for inline scripts/styles
    size_bytes INTEGER
);

CREATE INDEX IF NOT EXISTS idx_resources_page_id ON resources(page_id);

-- Historical snapshots of page state
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    content_hash TEXT NOT NULL,     -- SHA-256 of (title + desc + visible_text)
    dom_hash TEXT NOT NULL,         -- SHA-256 of raw HTML
    title TEXT,
    description TEXT,
    http_status INTEGER,
    link_count INTEGER DEFAULT 0,
    text_length INTEGER DEFAULT 0,
    captured_at TEXT NOT NULL       -- ISO 8601
);

CREATE INDEX IF NOT EXISTS idx_snapshots_page ON snapshots(page_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_session ON snapshots(session_id);

-- Analysis findings
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER REFERENCES pages(id) ON DELETE SET NULL,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    analyzer TEXT NOT NULL,
    finding_type TEXT NOT NULL,
    severity TEXT NOT NULL,         -- "critical" | "high" | "medium" | "low" | "info"
    title TEXT NOT NULL,            -- Max 200 chars
    description TEXT NOT NULL,      -- Max 2000 chars
    evidence TEXT NOT NULL,         -- Max 5000 chars
    recommendation TEXT NOT NULL,   -- Max 2000 chars
    location TEXT                   -- CSS selector or line number
);

CREATE INDEX IF NOT EXISTS idx_findings_session ON findings(session_id);
CREATE INDEX IF NOT EXISTS idx_findings_severity ON findings(severity);
CREATE INDEX IF NOT EXISTS idx_findings_type ON findings(finding_type);

-- Generated reports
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
    findings_by_severity TEXT,      -- JSON: {"critical": N, "high": N, ...}
    statistics TEXT,                -- JSON: detailed statistics
    timeline TEXT,                  -- JSON: session timeline
    configuration TEXT,             -- JSON: config snapshot
    recommendations TEXT,           -- JSON: grouped recommendations
    html_output TEXT,
    json_output TEXT,
    markdown_output TEXT
);
```

### 3.3 Data Dictionary

#### Table: websites

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| url | TEXT | NOT NULL | No | — | Original seed URL |
| domain | TEXT | NOT NULL | No | — | Extracted domain (urlparse.netloc) |
| started_at | TEXT (ISO 8601) | — | Yes | — | First crawl start timestamp |
| finished_at | TEXT (ISO 8601) | — | Yes | — | Last crawl completion timestamp |
| total_pages | INTEGER | — | No | 0 | Cumulative pages successfully crawled |
| total_errors | INTEGER | — | No | 0 | Cumulative pages with errors |

#### Table: sessions

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| website_id | INTEGER | FK → websites(id) ON DELETE CASCADE | No | — | Owning website |
| started_at | TEXT (ISO 8601) | NOT NULL | No | — | Session start timestamp |
| finished_at | TEXT (ISO 8601) | — | Yes | — | Session end timestamp |
| pages_crawled | INTEGER | — | No | 0 | Pages attempted |
| pages_parsed | INTEGER | — | No | 0 | Pages successfully parsed |
| findings_count | INTEGER | — | No | 0 | Total findings generated |
| config_snapshot | TEXT | — | No | '' | JSON dump of active configuration |

#### Table: pages

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| url | TEXT | NOT NULL | No | — | Original URL (before normalization) |
| normalized_url | TEXT | NOT NULL | No | — | Normalized canonical URL |
| website_id | INTEGER | FK → websites(id) ON DELETE CASCADE | No | — | Owning website |
| session_id | INTEGER | FK → sessions(id) ON DELETE CASCADE | No | — | Session that crawled this page |
| title | TEXT | — | Yes | — | Extracted `<title>` content |
| description | TEXT | — | Yes | — | Extracted meta description |
| headers | TEXT | — | Yes | — | JSON-encoded HTTP response headers |
| visible_text | TEXT | — | Yes | — | Extracted visible text (max 100KB) |
| dom_hash | TEXT | — | Yes | — | SHA-256 of raw HTML |
| page_hash | TEXT | — | Yes | — | SHA-256 of (title + desc + visible_text) |
| http_status | INTEGER | — | Yes | — | HTTP response status code |
| content_type | TEXT | — | Yes | — | Content-Type header value |
| depth | INTEGER | — | No | 0 | Crawl depth from seed URL |
| crawled_at | TEXT (ISO 8601) | — | Yes | — | Timestamp of crawl |
| error | TEXT | — | Yes | — | Error message if crawl failed |

#### Table: links

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| source_page_id | INTEGER | FK → pages(id) ON DELETE CASCADE | No | — | Page containing this link |
| target_url | TEXT | NOT NULL | No | — | Absolute target URL |
| link_type | TEXT | — | No | 'external' | "internal" or "external" |
| anchor_text | TEXT | — | Yes | — | Visible anchor text |
| rel_attributes | TEXT | — | Yes | — | Space-joined rel attribute values |
| is_broken | INTEGER | — | No | 0 | 0=unknown, 1=confirmed broken |

#### Table: resources

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| page_id | INTEGER | FK → pages(id) ON DELETE CASCADE | No | — | Owning page |
| url | TEXT | NOT NULL | No | — | Resource URL (absolute) |
| resource_type | TEXT | NOT NULL | No | — | "script", "style", or "image" |
| content | TEXT | — | Yes | — | Inline content (for inline scripts/styles) |
| size_bytes | INTEGER | — | Yes | — | Content-Length in bytes |

#### Table: snapshots

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| page_id | INTEGER | FK → pages(id) ON DELETE CASCADE | No | — | Page this snapshot belongs to |
| session_id | INTEGER | FK → sessions(id) ON DELETE CASCADE | No | — | Session that captured this snapshot |
| content_hash | TEXT | NOT NULL | No | — | SHA-256 of (title + desc + visible_text) |
| dom_hash | TEXT | NOT NULL | No | — | SHA-256 of raw HTML |
| title | TEXT | — | Yes | — | Title at snapshot time |
| description | TEXT | — | Yes | — | Description at snapshot time |
| http_status | INTEGER | — | Yes | — | HTTP status at snapshot time |
| link_count | INTEGER | — | No | 0 | Number of links on page |
| text_length | INTEGER | — | No | 0 | Visible text character count |
| captured_at | TEXT (ISO 8601) | NOT NULL | No | — | Snapshot timestamp |

#### Table: findings

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| page_id | INTEGER | FK → pages(id) ON DELETE SET NULL | Yes | — | Affected page (NULL for global findings) |
| session_id | INTEGER | FK → sessions(id) ON DELETE CASCADE | No | — | Session that produced this finding |
| analyzer | TEXT | NOT NULL | No | — | Analyzer name (e.g., "seo", "security") |
| finding_type | TEXT | NOT NULL | No | — | Machine-readable type (e.g., "keyword_stuffing") |
| severity | TEXT | NOT NULL | No | — | "critical", "high", "medium", "low", "info" |
| title | TEXT | NOT NULL | No | — | Human-readable title (max 200 chars) |
| description | TEXT | NOT NULL | No | — | Detailed description (max 2000 chars) |
| evidence | TEXT | NOT NULL | No | — | Supporting evidence (max 5000 chars) |
| recommendation | TEXT | NOT NULL | No | — | Remediation guidance (max 2000 chars) |
| location | TEXT | — | Yes | — | Specific location in page (CSS selector or line) |

#### Table: reports

| Column | Type | Constraints | Nullable | Default | Description |
|---|---|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | No | — | Auto-increment ID |
| website_id | INTEGER | FK → websites(id) ON DELETE CASCADE | No | — | Owning website |
| session_id | INTEGER | FK → sessions(id) ON DELETE CASCADE | No | — | Owning session |
| generated_at | TEXT (ISO 8601) | NOT NULL | No | — | Generation timestamp |
| executive_summary | TEXT | — | No | '' | 2-3 sentence summary |
| risk_score | REAL | — | No | 0.0 | Computed risk score (0.0–100.0) |
| total_pages | INTEGER | — | No | 0 | Total pages in session |
| total_findings | INTEGER | — | No | 0 | Total findings |
| total_errors | INTEGER | — | No | 0 | Total page errors |
| findings_by_severity | TEXT | — | Yes | — | JSON: severity → count |
| statistics | TEXT | — | Yes | — | JSON: detailed statistics |
| timeline | TEXT | — | Yes | — | JSON: session timeline |
| configuration | TEXT | — | Yes | — | JSON: config snapshot |
| recommendations | TEXT | — | Yes | — | JSON: grouped recommendations |
| html_output | TEXT | — | Yes | — | Rendered HTML report |
| json_output | TEXT | — | Yes | — | Rendered JSON report |
| markdown_output | TEXT | — | Yes | — | Rendered Markdown report |

### 3.4 Index Strategy

| Index | Table | Columns | Purpose |
|---|---|---|---|
| `idx_pages_normalized_url` | pages | normalized_url | Fast dedup lookup: "have we seen this URL before?" |
| `idx_pages_session_id` | pages | session_id | Session-scoped queries: "show me all pages from session 5" |
| `idx_pages_dom_hash` | pages | dom_hash | Duplicate content detection: "find all pages with same DOM" |
| `idx_pages_page_hash` | pages | page_hash | Content integrity checks across snapshots |
| `idx_links_source` | links | source_page_id | Graph engine: outbound link queries |
| `idx_links_target` | links | target_url | Graph engine: inbound link queries, broken link detection |
| `idx_resources_page_id` | resources | page_id | Resource-per-page queries |
| `idx_snapshots_page` | snapshots | page_id | Historical analysis: "get all snapshots for page X" |
| `idx_snapshots_session` | snapshots | session_id | Session-scoped snapshot queries |
| `idx_findings_session` | findings | session_id | Report generation: "get all findings for session 5" |
| `idx_findings_severity` | findings | severity | Report sorting: "show critical findings first" |
| `idx_findings_type` | findings | finding_type | Group findings by type |

### 3.5 Migration Strategy

```python
# migrations/001_initial_schema.py
def up(cursor):
    cursor.execute("CREATE TABLE schema_version ...")
    cursor.execute("CREATE TABLE websites ...")
    # ... all CREATE TABLE statements
    cursor.execute("INSERT INTO schema_version VALUES (1, datetime('now'), 'Initial schema')")

def down(cursor):
    # Reverse migration
    cursor.execute("DROP TABLE IF EXISTS reports")
    # ... drop all tables in reverse dependency order

# migrations/002_add_backlinks_table.py
def up(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS backlinks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            website_id INTEGER NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
            source_domain TEXT NOT NULL,
            target_url TEXT NOT NULL,
            anchor_text TEXT,
            first_seen TEXT
        )
    """)
    cursor.execute("INSERT INTO schema_version VALUES (2, datetime('now'), 'Add backlinks table')")

def down(cursor):
    cursor.execute("DROP TABLE IF EXISTS backlinks")
    cursor.execute("DELETE FROM schema_version WHERE version = 2")
```

On every `StorageBackend.connect()`, the Indexer:
1. Reads `MAX(version) FROM schema_version`
2. Applies all unapplied migration scripts sequentially
3. If any migration fails, rolls back and raises `MigrationError`

---

## 4. Data Flow

### 4.1 Full Crawl Session Sequence Diagram

```
USER          CLI        CRAWLER      PARSER       INDEXER      ANALYZER     REPORTER    FS
 |             |            |            |            |            |            |          |
 | crawl(url)  |            |            |            |            |            |          |
 |------------>|            |            |            |            |            |          |
 |             | create session          |            |            |            |          |
 |             |----------------------------------------------------->|            |          |
 |             | session_id              |            |            |            |          |
 |             |<-----------------------------------------------------|            |          |
 |             |            |            |            |            |            |          |
 |             | crawl(seeds, config)    |            |            |            |          |
 |             |----------->|            |            |            |            |          |
 |             |            |            |            |            |            |          |
 |             |            | [LOOP PER PAGE]         |            |            |          |
 |             |            |            |            |            |            |          |
 |             |            | HTTP GET   |            |            |            |          |
 |             |            |----------->| target     |            |            |          |
 |             |            |<-----------| website    |            |            |          |
 |             |            |            |            |            |            |          |
 |             |            | (url, status, headers, content, error)  |            |          |
 |             |            |----------->|            |            |            |          |
 |             |            |            | parse HTML |            |            |          |
 |             |            |            |----------->|            |            |          |
 |             |            |            | (Page, Links, Resources)   |            |          |
 |             |            |            |----------->|            |            |          |
 |             |            |            |            | BEGIN TRAN  |            |          |
 |             |            |            |            | INSERT page |            |          |
 |             |            |            |            | INSERT links|            |          |
 |             |            |            |            | INSERT resrc|            |          |
 |             |            |            |            | INSERT snap |            |          |
 |             |            |            |            | COMMIT      |            |          |
 |             |            |            |            | update Whoosh|           |          |
 |             |            |            |            |----------->|            |          |
 |             |            |            |            | (Page, ctx)|            |          |
 |             |            |            |            |            | analyze()  |          |
 |             |            |            |            |<-----------|            |          |
 |             |            |            |            | Finding[]  |            |          |
 |             |            |            |            | INSERT findings         |          |
 |             |            |            |            |------------------------>|          |
 |             |            | new URLs   |            |            |            |          |
 |             |<-----------|------------|------------|            |            |          |
 |             |            |            |            |            |            |          |
 |             |            | [END LOOP] |            |            |            |          |
 |             |            |            |            |            |            |          |
 |             | complete session        |            |            |            |          |
 |             |--------------------------------------------------->|            |          |
 |             |            |            |            |            |            |          |
 |             | generate(session_id)    |            |            |            |          |
 |             |------------------------------------------------------------------------>|
 |             |            |            |            |            |            | render   |
 |             |            |            |            |            |            | templates|
 |             |            |            |            |            |            |--------->|
 |             |            |            |            |            |            | .html    |
 |             |            |            |            |            |            | .json    |
 |             |            |            |            |            |            | .md      |
 |             |            |            |            |            |            |<---------|
 |             |<------------------------------------------------------------------------|
 |             |            |            |            |            |            |          |
 | summary     |            |            |            |            |            |          |
 |<------------|            |            |            |            |            |          |
```

### 4.2 Per-URL Data Flow (Step-by-Step)

1. Crawler dequeues normalized URL from scheduler
2. Crawler checks robots.txt compliance (if policy = "comply")
3. Crawler sends HTTP GET request with configured headers (User-Agent, Cookies, Auth)
4. Crawler applies retry logic on transient failures (429, 502, 503, 504)
5. Crawler produces `CrawlResult(url, status_code, headers, content, error)`
6. Parser receives CrawlResult
7. Parser extracts: title, description, visible text, links (with anchors), scripts (inline+src), images, stylesheets, LD+JSON, meta tags, hidden elements
8. Parser normalizes relative URLs to absolute
9. Parser computes dom_hash = SHA-256(raw HTML), page_hash = SHA-256(title + desc + visible_text)
10. Parser returns `(Page, list[Link], list[Resource])`
11. Indexer begins SQLite transaction
12. Indexer inserts Page, Links (with source_page_id), Resources (with page_id)
13. Indexer creates Snapshot (page_id, session_id, content_hash, dom_hash, captured_at)
14. Indexer commits transaction
15. Indexer updates Whoosh search index: url, title, description, visible_text
16. Indexer extracts discovered URLs from Links and feeds to scheduler
17. Analyzer receives Page + session context
18. Analyzer dispatches to each enabled analyzer (SEO, Security, Integrity, Link Analysis, Historical, Plugins)
19. Each analyzer returns `Finding[]`
20. Analyzer persists all Findings to SQLite
21. Repeat from step 1 for next URL in queue

### 4.3 Error Flow

```
Stage       Error Type         Behavior
------      ----------         --------
Crawler     Network timeout    Retry up to max_retries; if exhausted, store Page with error field
Crawler     HTTP 4xx           Skip URL; store Page with error field; do NOT retry
Crawler     HTTP 5xx           Retry up to max_retries; if exhausted, skip
Crawler     DNS failure        Skip URL; store Page with error field
Crawler     Redirect loop      Stop after max_redirects; store Page with error field

Parser      Malformed HTML     Parse leniently; extract what's possible; store partial Page
Parser      Encoding error     Attempt chardet detection; fall back to utf-8 replacement chars

Indexer     SQLite locked      Retry with exponential backoff (WAL mode mitigates)
Indexer     Disk full          Abort pipeline; exit code 4
Indexer     Permission denied  Abort pipeline; exit code 4

Analyzer    Plugin exception   Log error; continue to next analyzer; partial findings OK
Analyzer    Timeout (plugin)   Kill subprocess; log error; continue

Reporter    Template error     Log error; generate available formats; skip failed format
Reporter    Disk full          Abort report generation; exit code 4
```

---

## 5. Third-Party Integrations

### 5.1 Python Library Dependencies

| Library | Version | Purpose | License | Stdlib? |
|---|---|---|---|---|
| httpx | >= 0.25 | Async HTTP client with HTTP/2 support | BSD | No |
| beautifulsoup4 | >= 4.12 | HTML parsing and traversal | MIT | No |
| lxml | >= 4.9 | Fast lenient HTML/XML parser | BSD | No |
| whoosh | >= 2.7 | Pure-Python full-text search engine | BSD | No |
| jinja2 | >= 3.1 | HTML/Markdown template rendering | BSD | No |
| sqlite3 | (stdlib) | SQLite database driver | — | Yes |
| argparse | (stdlib) | CLI argument parsing | — | Yes |
| multiprocessing | (stdlib) | Plugin subprocess isolation | — | Yes |
| asyncio | (stdlib) | Async I/O for concurrent crawling | — | Yes |
| hashlib | (stdlib) | SHA-256 hash computation | — | Yes |
| json | (stdlib) | JSON serialization/deserialization | — | Yes |
| csv | (stdlib) | CSV import for backlink datasets | — | Yes |
| yaml (PyYAML) | >= 6.0 | Configuration file parsing | MIT | No |
| urlparse (urllib.parse) | (stdlib) | URL parsing and normalization | — | Yes |

### 5.2 Authentication Integrations

#### HTTP Basic Authentication

```
Configuration:
  auth: "username:password"

Implementation:
  headers["Authorization"] = "Basic " + base64("username:password")

Usage:
  sentinel crawl https://staging.example.com --auth admin:pass123
```

#### Bearer Token Authentication

```
Configuration:
  bearer_token: "eyJhbGciOiJIUzI1NiIs..."

Implementation:
  headers["Authorization"] = "Bearer " + bearer_token

Usage:
  sentinel crawl https://api.example.com --bearer eyJhbG...
```

#### Cookie-Based Authentication

```
Configuration:
  cookies:
    sessionid: "abc123"
    csrftoken: "xyz789"

Implementation:
  headers["Cookie"] = "sessionid=abc123; csrftoken=xyz789"

Usage:
  sentinel crawl https://admin.example.com --cookie sessionid=abc123 --cookie csrftoken=xyz789
```

### 5.3 robots.txt Protocol Integration

```
Compliance mode: robots_policy = "comply"

Implementation:
  1. On first request to a new domain:
     a. Fetch https://<domain>/robots.txt
     b. If unreachable: assume allowed, proceed
     c. Parse with Python's urllib.robotparser.RobotFileParser
     d. Cache for 1 hour (in-memory dict: domain → RobotFileParser + timestamp)

  2. Before each URL crawl:
     a. Check cache; re-fetch if expired
     b. Call robot_parser.can_fetch(user_agent, url)
     c. If disallowed: skip URL, log info

  Ignore mode: robots_policy = "ignore"
    - No robots.txt check performed

  Crawl-Delay compliance:
    - If Crawl-Delay: N is specified, add delay between requests to same domain
    - Minimum delay: 1 second (configurable)
```

### 5.4 Data Import Formats

#### Backlink Dataset (CSV)

```csv
source_domain,target_url,anchor_text,first_seen
example.com,https://target.com/page1,click here,2024-01-15
blog.example.org,https://target.com/page2,read more,2024-02-01
```

| Column | Type | Required | Description |
|---|---|---|---|
| source_domain | TEXT | Yes | Domain hosting the backlink |
| target_url | TEXT | Yes | Full URL being linked to |
| anchor_text | TEXT | No | Visible anchor text |
| first_seen | TEXT (ISO 8601) | No | Date of first observation |

#### Backlink Dataset (JSON)

```json
[
  {
    "source_domain": "example.com",
    "target_url": "https://target.com/page1",
    "anchor_text": "click here",
    "first_seen": "2024-01-15"
  }
]
```

### 5.5 Planned Future Integrations (v2+)

| Integration | Version | Purpose | Status |
|---|---|---|---|
| PostgreSQL | v2 | Alternative storage backend | Planned |
| MySQL | v2 | Alternative storage backend | Planned |
| Redis | v2 | Distributed crawl queue | Planned |
| Playwright/Selenium | v2 | Browser-based JS rendering | Planned |
| FastAPI/Uvicorn | v2 | REST API server | Planned |
| S3 / GCS / Azure Blob | v3 | Cloud storage adapters | Exploratory |
| GitHub Actions | v3 | CI/CD plugin for automated crawling | Exploratory |
| Celery / Dramatiq | v2 | Distributed task queue | Planned |
| Prometheus metrics | v2 | Operational monitoring | Planned |
| OAuth2 / OIDC | v2 | Multi-user authentication | Planned |

---

## Enterprise Architecture Amendment

### A. Deployment profiles and authoritative responsibilities

| Profile | Control plane | Durable store | Queue/cache | Blob/artifact store | Runtime |
|---|---|---|---|---|---|
| Enterprise (default) | FastAPI | PostgreSQL | Redis | S3-compatible (MinIO/AWS/GCS/Azure) | API + horizontally scaled workers |
| Offline/local | CLI | SQLite | In-process queue | Local filesystem | Single process |

Both profiles use the same versioned domain contracts. Enterprise task payloads carry
IDs and artifact references, not full HTML bodies or credentials. PostgreSQL owns
business state; Redis is disposable transport/cache/lease infrastructure.

### B. Enterprise data model requirements

Every enterprise business table SHALL include `tenant_id` and indexes/uniqueness
constraints SHALL begin with that column. Enterprise identifiers SHALL use UUIDs.
Required durable entities include organizations/tenants, users, memberships/roles,
websites, crawl jobs, URL frontier items, pages, links, resources, snapshots,
findings, reports, artifact references, task attempts, API keys, and audit events.

Crawl jobs SHALL use an explicit state machine (`queued`, `running`, `cancelling`,
`completed`, `failed`, `cancelled`) with guarded transitions, an idempotency key,
lease/heartbeat metadata, retry counters, and a durable error summary. At-least-once
worker delivery SHALL be safe through unique tenant-scoped keys and transactional
upserts.

### C. Enterprise pipeline

```mermaid
flowchart LR
    CLIENT[CLI / API client] --> API[FastAPI control plane]
    API --> PG[(PostgreSQL)]
    API --> REDIS[(Redis queues/cache/leases)]
    REDIS --> CW[Crawler workers]
    CW --> PW[Parser workers]
    PW --> IW[Indexer workers]
    IW --> AW[Deterministic analyzer workers]
    AW --> RW[Reporter workers]
    CW & PW & IW & AW & RW --> PG
    CW & PW & RW --> S3[(S3-compatible artifacts)]
    API & CW & PW & IW & AW & RW --> OBS[OpenTelemetry / metrics / redacted logs]
    API --> AUDIT[Append-only audit chain]
    AUDIT --> PG
```

Each stage consumes a versioned task envelope containing tenant ID, job ID, input
IDs/artifact references, attempt number, and idempotency key. Workers acknowledge a
task only after durable state is committed. Retryable errors use bounded exponential
backoff; exhausted tasks enter a dead-letter state for operator inspection.

### D. Storage and search

`StorageBackend` is an async repository/unit-of-work boundary. The PostgreSQL
implementation uses SQLAlchemy 2 async sessions, connection pooling, migrations,
optimistic concurrency, tenant-scoped query helpers, and PostgreSQL full-text/trigram
search. The SQLite implementation is a synchronous offline adapter and may use
Whoosh for local search; SQLite WAL does not satisfy enterprise concurrency or HA.

Raw HTTP bodies, generated reports, and large resources SHALL be stored as immutable
content-addressed artifacts. Database rows store tenant-scoped object keys, SHA-256
checksums, content type, size, encryption metadata, retention policy, and creation
metadata. Enterprise mode uses S3-compatible storage; offline mode uses a filesystem
adapter.

### E. Identity, security, and governance

The API SHALL authenticate OIDC/JWT users and hashed API keys, resolve tenant context,
and authorize roles (`admin`, `operator`, `analyst`, `viewer`) before service calls.
All administrative, authentication, configuration, job, finding, report, and artifact
operations SHALL append an audit event. Audit events are immutable and hash-linked
per tenant. Rate limits, quotas, request IDs, idempotency keys, CORS/host policy,
body limits, and secret redaction are mandatory controls.

Subprocess execution alone is not considered a security sandbox. Plugins require
explicit capabilities and restricted process/container execution, with no default
network, database, or artifact-store access.

### F. Operational requirements

The enterprise deployment SHALL expose liveness/readiness health checks and metrics
for API latency, queue depth, task age, retries/dead letters, crawl throughput,
HTTP failures, database pool saturation, artifact failures, and tenant quota use.
OpenTelemetry trace context SHALL flow from API request through worker tasks. Backup,
restore, retention, deletion, migration rollback, incident response, and disaster
recovery runbooks SHALL be versioned with the deployment configuration.

---

*End of SAD.md*
