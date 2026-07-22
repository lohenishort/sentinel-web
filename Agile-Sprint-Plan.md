# Agile Project Schedule & Sprint Plan

## Sentinel Web
### Local-First Website Intelligence & Integrity Monitoring Platform

| Field | Value |
|---|---|
| Document ID | ASP-SENTINEL-001 |
| Version | 1.0 |
| Status | Final |
| Classification | Internal Engineering |
| Methodology | Scrum |
| Sprint Duration | 2 weeks |
| Team Size | 5 people |
| Total Sprints | 12 (6 months) |
| Start Date | Sprint 1, Week 1 |
| Target Release | End of Sprint 12 |

---

## Table of Contents

1. [Product Backlog](#1-product-backlog)
2. [Sprint Plan & Milestone Breakdown](#2-sprint-plan--milestone-breakdown)
3. [Resource Allocation](#3-resource-allocation)
4. [Risk Register](#4-risk-register)
5. [Definition of Done](#5-definition-of-done)

---

## 1. Product Backlog

**Story Point Scale:** Fibonacci (1, 2, 3, 5, 8, 13, 21)

**Priority Legend:**
- **Must Have (MVP):** Required for Milestone 1 demo
- **Should Have (v1):** Required for v1.0 release
- **Could Have (v2):** Deferred to post-v1
- **Won't Have Now (v3+):** Future roadmap

---

### EPIC 1: Crawler Engine

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-001 | As Alex, I want HTTP GET crawling so I can passively analyze websites | Feature | Must Have | 5 | — | GIVEN a valid HTTPS URL, WHEN crawl runs, THEN HTTP GET is sent; GIVEN non-http(s) scheme, THEN URL is rejected |
| SW-002 | As Jordan, I want URL normalization so duplicates are detected | Feature | Must Have | 5 | — | GIVEN `https://EXAMPLE.com/Page#section`, WHEN normalized, THEN result is `https://example.com/Page`; query params sorted alphabetically |
| SW-003 | As Carlos, I want same-domain-only scoping so client crawls stay on their site | Feature | Must Have | 3 | SW-002 | GIVEN `same_domain_only: true`, WHEN crawling, THEN only seed domain pages are crawled |
| SW-004 | As Jordan, I want configurable crawl depth and max pages so I can scope crawls | Feature | Must Have | 3 | SW-001 | GIVEN `--depth 2`, WHEN a depth-2 page is crawled, THEN its links are NOT queued; GIVEN `--max-pages 100`, THEN crawl stops at 100 |
| SW-005 | As Riley, I want configurable concurrent workers (1-50) so I can balance speed vs server load | Feature | Must Have | 5 | SW-001 | GIVEN `--workers 10`, THEN up to 10 concurrent requests are active; GIVEN `--workers 1`, THEN sequential |
| SW-006 | As Priya, I want configurable request timeouts so slow pages don't hang my crawl | Feature | Must Have | 2 | SW-001 | GIVEN `--timeout 5`, WHEN a page exceeds 5s, THEN timeout error is recorded |
| SW-007 | As Alex, I want URL deduplication so I don't analyze pages twice | Feature | Must Have | 3 | SW-002 | GIVEN 10 links where 3 are already crawled, THEN only 7 new URLs are queued |
| SW-008 | As Maria, I want redirect loop detection so infinite redirects don't stall crawls | Feature | Must Have | 3 | SW-001 | GIVEN a URL redirecting 15 times with max_redirects=10, THEN redirect stops at 10 with error |
| SW-009 | As Priya, I want robots.txt compliance so I respect website policies | Feature | Must Have | 5 | SW-001 | GIVEN `robots_policy: comply`, THEN `Disallow` paths are skipped; GIVEN `--no-robots`, THEN ignored |
| SW-010 | As Jordan, I want retry logic for transient errors (429/502/503/504) so temp issues aren't false negatives | Feature | Must Have | 5 | SW-001 | GIVEN HTTP 503 with `--retries 3`, THEN retried 3 times before recording error; GIVEN HTTP 404, THEN NOT retried |
| SW-011 | As Maria, I want cookie-based auth so I can crawl behind login walls | Feature | Should Have | 3 | SW-001 | GIVEN `--cookie session=abc`, THEN `Cookie: session=abc` header is included |
| SW-012 | As Jordan, I want HTTP Basic Auth so I can crawl staging behind .htaccess | Feature | Should Have | 2 | SW-001 | GIVEN `--auth admin:pass`, THEN `Authorization: Basic` header is included |
| SW-013 | As Jordan, I want Bearer token auth so I can crawl API-protected pages | Feature | Should Have | 2 | SW-001 | GIVEN `--bearer eyJ...`, THEN `Authorization: Bearer` header is included |
| SW-014 | As Sam, I want incremental crawling so re-crawls only fetch changed pages | Feature | Should Have | 8 | SW-007, SW-038 | GIVEN a site previously crawled with 500 pages, WHEN re-crawled incrementally, THEN only changed pages are re-fetched |
| SW-015 | As Alex, I want crawl resume so 10K-page audits survive network blips | Feature | Should Have | 8 | SW-001 | GIVEN crawl interrupted at 5K pages, WHEN `--resume` is used, THEN continues from persisted queue |
| SW-016 | As Alex, I want guarantee that JS from target sites is never executed | Feature | Must Have | 1 | — | GIVEN `<script>alert(1)</script>`, WHEN crawled, THEN script is extracted as text only, never executed |
| SW-017 | As Alex, I want configurable User-Agent so I can identify my crawler | Feature | Should Have | 1 | SW-001 | GIVEN `--user-agent "SentinelWeb/1.0"`, THEN User-Agent header matches |

**Epic 1 Total:** 17 stories | 64 points

---

### EPIC 2: Parser Engine

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-018 | As Maria, I want `<title>` extraction so I can detect missing titles | Feature | Must Have | 2 | — | GIVEN `<title>My Page</title>`, THEN title="My Page"; missing → None |
| SW-019 | As Maria, I want meta description extraction so SEO analysis works | Feature | Must Have | 2 | — | GIVEN `<meta name="description" content="Summary">`, THEN desc="Summary" |
| SW-020 | As Priya, I want visible text extraction (excluding script/style) so content hashing is accurate | Feature | Must Have | 3 | — | GIVEN "Hello" + `<script>x</script>`, THEN visible text = "Hello" (no script content) |
| SW-021 | As Maria, I want `<a href>` link extraction with anchor text and rel so link analysis works | Feature | Must Have | 3 | — | GIVEN `<a href="/about" rel="nofollow">About</a>`, THEN Link(anchor="About", rel="nofollow") |
| SW-022 | As Alex, I want `<script>` extraction (inline + src) so security analysis detects obfuscation | Feature | Must Have | 3 | — | GIVEN `<script src="/a.js">`, THEN Resource(type="script", url="/a.js"); inline content captured |
| SW-023 | As Alex, I want `<img>` extraction (src + alt) so broken images are detected | Feature | Should Have | 2 | — | GIVEN `<img src="/logo.png" alt="Logo">`, THEN Resource(type="image") |
| SW-024 | As Maria, I want `<link rel="stylesheet">` extraction so external stylesheets are auditable | Feature | Should Have | 2 | — | GIVEN `<link rel="stylesheet" href="/s.css">`, THEN Resource(type="style") |
| SW-025 | As Maria, I want JSON-LD structured data extraction so schema.org markup is verifiable | Feature | Should Have | 3 | — | GIVEN `<script type="application/ld+json">{"@type":"Article"}`, THEN extracted |
| SW-026 | As Sam, I want SHA-256 DOM hash so I have cryptographic HTML fingerprint | Feature | Must Have | 2 | — | GIVEN two identical HTML docs, THEN dom_hash matches; one character diff → mismatch |
| SW-027 | As Sam, I want SHA-256 page hash of (title+desc+text) so content changes survive HTML refactoring | Feature | Must Have | 2 | SW-018, SW-019, SW-020 | GIVEN CSS class rename only, THEN dom_hash differs but page_hash unchanged |
| SW-028 | As Riley, I want lenient HTML parsing so real-world broken markup doesn't crash | Feature | Must Have | 5 | — | GIVEN unclosed tags/nested errors, THEN parser extracts as much data as possible without exception |
| SW-029 | As Maria, I want relative-to-absolute URL resolution so all links are resolvable | Feature | Must Have | 3 | — | GIVEN base `https://x.com/dir/` + `../page`, THEN resolves to `https://x.com/page` |
| SW-030 | As Alex, I want hidden element detection (display:none, visibility:hidden, opacity:0) so cloaked content is flagged | Feature | Must Have | 5 | — | GIVEN `<div style="display:none">hidden</div>`, THEN element is captured for hidden content analysis |
| SW-031 | As Maria, I want `<meta>` tag extraction by name/property so OG tags are auditable | Feature | Should Have | 2 | — | GIVEN `<meta property="og:title" content="T">`, THEN extracted correctly |

**Epic 2 Total:** 14 stories | 39 points

---

### EPIC 3: Indexer & Storage

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-032 | As Alex, I want SQLite persistence of all objects so crawl data survives between sessions | Feature | Must Have | 8 | — | GIVEN 100 pages crawled, THEN 100 rows in pages table |
| SW-033 | As Priya, I want full-text search via Whoosh so I can find content across crawls | Feature | Must Have | 8 | SW-032 | GIVEN "privacy policy" in crawled site, WHEN `sentinel search "privacy policy"`, THEN results include matching pages |
| SW-034 | As Riley, I want duplicate URL rejection within session so storage isn't wasted | Feature | Must Have | 3 | SW-032, SW-002 | GIVEN same normalized URL submitted twice in session, THEN second submission is skipped |
| SW-035 | As Jordan, I want transactional commits for Page+Links+Resources so crashes don't corrupt data | Feature | Must Have | 5 | SW-032 | GIVEN crash during write, THEN either all related objects exist OR none (no orphans) |
| SW-036 | As Taylor, I want versioned schema migrations so DB upgrades are safe | Feature | Should Have | 5 | SW-032 | GIVEN DB at schema v1, WHEN app upgrades to v2, THEN migrations apply sequentially |
| SW-037 | As Sam, I want version history per URL across sessions so I can compare snapshots | Feature | Should Have | 5 | SW-032 | GIVEN page crawled in sessions 1 and 2, THEN two snapshots exist with different timestamps |
| SW-038 | As Alex, I want a Snapshot created for every crawled page so history works from crawl 1 | Feature | Must Have | 3 | SW-032 | GIVEN a page is crawled, THEN a Snapshot row exists with matching hashes |
| SW-039 | As Taylor, I want abstract StorageBackend protocol so future DB backends are pluggable | Feature | Could Have | 8 | SW-032 | GIVEN a new backend implementation, WHEN Indexer uses it, THEN no Analyzer/Crawler changes needed |
| SW-040 | As Priya, I want WAL mode enabled for better concurrent read performance | Technical Debt | Must Have | 2 | SW-032 | PRAGMA journal_mode=WAL on connect |
| SW-041 | As Jordan, I want query API for sessions, pages, findings so Reporter can generate reports | Feature | Must Have | 5 | SW-032 | get_session(), get_page_by_url(), get_findings_by_session() all work |

**Epic 3 Total:** 10 stories | 52 points

---

### EPIC 4: Analyzer Engine — SEO

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-042 | As Maria, I want missing `<title>` detection so I can fix unranked pages | Feature | Must Have | 2 | SW-018 | GIVEN no `<title>`, THEN finding type="missing_title", severity="high" |
| SW-043 | As Maria, I want missing meta description detection so click-through rates improve | Feature | Must Have | 2 | SW-019 | GIVEN no `<meta name="description">`, THEN type="missing_description", severity="medium" |
| SW-044 | As Maria, I want keyword stuffing detection (word >15x, >=4 chars, not stopword) so I catch over-optimization | Feature | Must Have | 5 | SW-020 | GIVEN "cheap" appears 50x, THEN finding with top-5 keyword counts; "the" at 100x excluded |
| SW-045 | As Alex, I want hidden content detection so cloaked spam is identified | Feature | Must Have | 5 | SW-030 | GIVEN `<div style="display:none">buy pills</div>`, THEN type="hidden_content", severity="high" |
| SW-046 | As Alex, I want hidden link detection so links in hidden containers are flagged | Feature | Must Have | 3 | SW-021, SW-030 | GIVEN `<div hidden><a href="spam.com">click</a>`, THEN type="hidden_links", severity="high" |
| SW-047 | As Maria, I want spam anchor text detection so known spam keywords in links are flagged | Feature | Should Have | 3 | SW-021 | GIVEN anchor="buy cheap viagra", THEN type="spam_anchor_text", severity="medium" |
| SW-048 | As Carlos, I want duplicate content detection so identical DOM hash pages are reported | Feature | Should Have | 5 | SW-026 | GIVEN two URLs with same dom_hash, THEN type="duplicate_content", severity="high" |
| SW-049 | As Maria, I want missing viewport detection so mobile-unfriendly pages are found | Feature | Could Have | 1 | SW-031 | GIVEN no `<meta name="viewport">`, THEN type="missing_viewport", severity="info" |

**Epic 4 Total:** 8 stories | 26 points

---

### EPIC 4b: Analyzer Engine — Security

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-050 | As Alex, I want obfuscated JS detection (`\x`, fromCharCode, atob, escape, eval) so malicious scripts are identified | Feature | Must Have | 5 | SW-022 | GIVEN `eval(atob('cGFzc3dvcmQ='))`, THEN findings for both obfuscation AND base64 |
| SW-051 | As Alex, I want base64 payload detection in HTML (>40 chars, decodes to JS) so encoded malware is caught | Feature | Must Have | 5 | SW-022 | GIVEN base64 string >40 chars decoding to JS keywords, THEN type="base64_payload" |
| SW-052 | As Alex, I want hidden iframe detection (w=0, h=0, display:none) so clickjacking/DTD vectors are found | Feature | Must Have | 3 | SW-022 | GIVEN `<iframe style="width:0;height:0" src="evil.com">`, THEN type="hidden_iframe", severity="high" |
| SW-053 | As Alex, I want suspicious redirect detection (document/window/top.location) so redirect attacks are found | Feature | Should Have | 3 | SW-022 | GIVEN `document.location='http://evil.com'`, THEN type="suspicious_redirect" |
| SW-054 | As Alex, I want suspicious inline event detection (onload/onerror/onclick with JS URLs) so event-based attacks are found | Feature | Should Have | 3 | SW-022 | GIVEN `<body onload="eval(atob('...'))">`, THEN type="suspicious_inline_event" |
| SW-055 | As Jordan, I want mixed content detection (HTTPS→HTTP resources) so browser warnings are prevented | Feature | Should Have | 3 | SW-022, SW-023, SW-024 | GIVEN HTTPS page with `<script src="http://cdn.com/a.js">`, THEN type="mixed_content" |

**Epic 4b Total:** 6 stories | 22 points

---

### EPIC 4c: Analyzer Engine — Integrity, Historical & Link

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-056 | As Sam, I want DOM hash comparison against previous snapshot so HTML changes are detectable | Feature | Must Have | 3 | SW-026, SW-038 | GIVEN dom_hash differs from snapshot, THEN type="dom_divergence" |
| SW-057 | As Jordan, I want content hash comparison so content changes survive HTML refactoring | Feature | Must Have | 3 | SW-027, SW-038 | GIVEN page_hash differs from snapshot, THEN type="content_divergence", severity="medium" |
| SW-058 | As Jordan, I want title change detection between snapshots so accidental title mods are caught | Feature | Should Have | 2 | SW-018, SW-038 | GIVEN title changed from "Home" to "Casino", THEN type="title_change" |
| SW-059 | As Jordan, I want HTTP status change detection (200→404, 200→500) so down pages are alerted | Feature | Should Have | 2 | SW-038 | GIVEN status changed from 200 to 404, THEN type="status_change", severity="high" |
| SW-060 | As Sam, I want zero findings when no previous snapshot exists so first crawls don't false-positive | Feature | Must Have | 1 | SW-038 | GIVEN first-time crawl, THEN historical analyzer returns [] |
| SW-061 | As Maria, I want internal/external link classification and inbound count so orphan pages are detected | Feature | Must Have | 5 | SW-021 | GIVEN page B with zero inbound internal links, THEN flagged as orphan |
| SW-062 | As Maria, I want broken link detection so 404s and dead links are found | Feature | Should Have | 5 | SW-021 | GIVEN link to URL that returned 404, THEN flagged as broken |
| SW-063 | As Alex, I want excessive external link detection (>50) so link farm pages are identified | Feature | Should Have | 2 | SW-021 | GIVEN page with 75 external links, THEN type="excessive_external_links" |

**Epic 4c Total:** 8 stories | 23 points

---

### EPIC 4d: Analyzer Engine — Framework

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-064 | As Taylor, I want dispatcher that runs each enabled analyzer per page so plugins plug in easily | Feature | Must Have | 5 | — | GIVEN `enabled: [seo, security]`, THEN both run; GIVEN `enabled: [seo]`, THEN security does NOT run |
| SW-065 | As Sam, I want deterministic findings so same input always produces same output | Feature | Must Have | 3 | — | GIVEN same Page + config twice, THEN identical Finding[] both times |
| SW-066 | As Sam, I want evidence in every Finding so findings are verifiable | Feature | Must Have | 2 | — | GIVEN keyword_stuffing finding, THEN evidence contains specific keywords + counts |
| SW-067 | As Carlos, I want severity levels (critical/high/medium/low/info) on every finding so reports are prioritized | Feature | Must Have | 2 | — | GIVEN hidden iframe, THEN severity="high"; GIVEN missing viewport, THEN severity="info" |
| SW-068 | As Riley, I want error pages (HTTP >=400) skipped by analyzers so 404s don't generate SEO noise | Feature | Must Have | 2 | — | GIVEN HTTP 404 page, THEN zero SEO/Security findings generated |
| SW-069 | As Taylor, I want analyzer failure isolation so one bad plugin doesn't block the report | Feature | Must Have | 3 | — | GIVEN plugin raises exception, THEN error is logged, other analyzers continue, report still generated |

**Epic 4d Total:** 6 stories | 17 points

---

### EPIC 5: Reporter Engine

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-070 | As Carlos, I want HTML report generation so I can send branded reports to clients | Feature | Must Have | 5 | SW-032 | Valid HTML5 file created in output dir; renders correctly in browser |
| SW-071 | As Riley, I want JSON report generation so CI/CD pipelines can parse findings | Feature | Must Have | 3 | SW-032 | Valid JSON; `json.loads()` succeeds |
| SW-072 | As Priya, I want Markdown report generation so I can read in editor or commit to git | Feature | Should Have | 3 | SW-032 | Valid Markdown; renders correctly on GitHub |
| SW-073 | As Carlos, I want executive summary + risk score in every report so non-technical users get the bottom line | Feature | Must Have | 3 | SW-070 | Every report contains 2-3 sentence summary + risk score 0.0-100.0 |
| SW-074 | As Carlos, I want weighted risk score calculation so severe findings have proportional impact | Feature | Must Have | 3 | SW-067 | Given 100 pages + 5 high findings → score = 2.5; 0 findings → 0.0; 1 critical on 1 page → 100.0 |
| SW-075 | As Alex, I want findings sorted by severity (critical first) and grouped by analyzer so I see most important first | Feature | Must Have | 3 | SW-067 | Critical before high before medium; same-analyzer findings grouped under analyzer heading |
| SW-076 | As Alex, I want XSS sanitization in HTML reports so evidence text can't execute JS | Feature | Must Have | 2 | SW-070 | GIVEN evidence with `<script>alert(1)</script>`, THEN escaped in HTML, no execution |
| SW-077 | As Carlos, I want statistics, timeline, and config snapshot in reports so reports are self-contained | Feature | Must Have | 3 | SW-073 | Report includes: total_pages, total_findings, severity breakdown, session timeline, config JSON |

**Epic 5 Total:** 8 stories | 25 points

---

### EPIC 6: Graph Engine

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-078 | As Maria, I want site graph (page→page links) so I can visualize structure and find orphans | Feature | Should Have | 8 | SW-032, SW-021 | GIVEN 3 interconnected pages, THEN `get_outbound(page_id)` returns all outgoing links |
| SW-079 | As Alex, I want resource graph (page→script/style/image) so I can trace malicious includes | Feature | Should Have | 5 | SW-032, SW-022 | GIVEN page loading script.js + style.css, THEN both resources linked to page |
| SW-080 | As Alex, I want domain graph (cross-domain connections) so I can trace connections to malicious domains | Feature | Should Have | 5 | SW-032, SW-021 | GIVEN site linking to cdn.x.com and analytics.com, THEN `get_domain_connections()` returns both |
| SW-081 | As Sam, I want GraphML export so I can import into Gephi/Cytoscape | Feature | Could Have | 3 | SW-078 | Valid GraphML document returned from `export_graphml()` |
| SW-082 | As Maria, I want inbound link query so I can identify orphan pages | Feature | Should Have | 3 | SW-078 | GIVEN page B with zero inbound, THEN `get_inbound(page_b)` returns empty |

**Epic 6 Total:** 5 stories | 24 points

---

### EPIC 7: Plugin System

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-083 | As Taylor, I want stable PluginBase interface (initialize/analyze/metadata/version) so I can build plugins with clear contract | Feature | Should Have | 8 | — | GIVEN a Python file implementing PluginBase, THEN `initialize()` called at startup, `analyze()` per page |
| SW-084 | As Alex, I want subprocess isolation so malicious plugins can't crash the main process | Feature | Must Have | 8 | SW-083 | GIVEN plugin calling `os._exit(1)`, THEN only subprocess dies; pipeline continues |
| SW-085 | As Taylor, I want filesystem plugin discovery so installing a plugin is dropping a file in a folder | Feature | Should Have | 5 | SW-083 | GIVEN `plugin_dirs: [./plugins]` and valid plugin at `./plugins/custom.py`, THEN discovered, loaded, logged |
| SW-086 | As Alex, I want plugins constrained to read-only (no DB, no network) so third-party plugins can't exfiltrate | Feature | Should Have | 5 | SW-084 | GIVEN plugin attempting DB write, THEN prevented or lacks access |
| SW-087 | As Taylor, I want version compatibility declaration so mismatches are caught at load time | Feature | Should Have | 3 | SW-083 | GIVEN plugin declaring v0.1 compat, WHEN loaded in incompatible v0.2, THEN skipped with warning |
| SW-088 | As Alex, I want plugin code signature validation (if signed) so only trusted plugins load | Feature | Could Have | 5 | SW-083 | GIVEN signed plugin, WHEN signature validates, THEN loaded; invalid → skipped |

**Epic 7 Total:** 6 stories | 34 points

---

### EPIC 8: CLI & Configuration

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-089 | As Priya, I want `sentinel crawl <url>` so I can start a crawl with one command | Feature | Must Have | 5 | SW-001, SW-018, SW-032, SW-064, SW-070 | GIVEN `sentinel crawl https://example.com`, THEN crawl+analysis+report completes |
| SW-090 | As Carlos, I want `sentinel crawl-file <path>` so I can batch-crawl from a URL list | Feature | Should Have | 3 | SW-089 | GIVEN file with 3 URLs, THEN all 3 crawled sequentially |
| SW-091 | As Priya, I want `sentinel search <query>` so I can find content across crawl history | Feature | Must Have | 3 | SW-033 | GIVEN crawled site with "privacy policy", THEN search returns matching pages with title + URL |
| SW-092 | As Carlos, I want `sentinel report <session-id>` so I can regenerate reports without re-crawling | Feature | Should Have | 3 | SW-070 | GIVEN session ID 5 in DB, THEN reports regenerated from stored data |
| SW-093 | As Carlos, I want `sentinel sessions` so I can view past crawl sessions | Feature | Should Have | 2 | SW-032 | GIVEN 3 sessions in DB, THEN list with ID, date, URL, page count |
| SW-094 | As Taylor, I want `sentinel version` so I can verify my development version | Feature | Should Have | 1 | — | Prints semver string, exits 0 |
| SW-095 | As Priya, I want YAML config file so I don't type all options every time | Feature | Must Have | 5 | — | GIVEN valid `sentinel_web.yaml`, THEN values applied correctly |
| SW-096 | As Jordan, I want CLI flags to override config file so I can temporarily change settings | Feature | Must Have | 3 | SW-095 | GIVEN config workers=5, WHEN `--workers 10`, THEN 10 workers; invalid YAML → exit 2 |

**Epic 8 Total:** 8 stories | 25 points

---

### EPIC 9: Testing & Quality

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-097 | As Riley, I want pytest unit test framework so I can trust correctness | Technical Debt | Must Have | 3 | — | All tests pass on Linux/Windows/macOS |
| SW-098 | As Riley, I want test fixtures (valid, malformed, seo_spam, security_obfuscated, empty HTML) so analyzers are tested against known inputs | Technical Debt | Must Have | 5 | SW-018, SW-042, SW-050 | GIVEN seo_spam.html, THEN keyword stuffing + hidden content findings; security_obfuscated → obfuscation findings |
| SW-099 | As Riley, I want integration tests for pipeline stages so end-to-end flow is verified | Technical Debt | Should Have | 8 | SW-089 | Crawler+Parser tested together; Indexer+Analyzer tested together |
| SW-100 | As Jordan, I want performance benchmarks (throughput, memory, latency) so regressions are caught | Technical Debt | Should Have | 5 | SW-089 | pytest-benchmark reports; throughput >=5 pages/s; memory <=500MB |
| SW-101 | As Jordan, I want cross-platform CI (Linux, Windows, macOS) so all platforms are verified | Technical Debt | Should Have | 5 | SW-097 | PR CI runs on all 3 platforms; all must pass before merge |
| SW-102 | As Riley, I want coverage enforcement (Parser 95%, Analyzer 90%, Reporter 85%, Crawler/Indexer 80%) so untested code is caught | Technical Debt | Should Have | 5 | SW-097 | CI gate: coverage below target fails PR |
| SW-103 | As Riley, I want malformed HTML edge case tests so parser handles real-world broken markup | Technical Debt | Should Have | 3 | SW-028 | Null bytes, unclosed tags, encoding errors tested |

**Epic 9 Total:** 7 stories | 34 points

---

### EPIC 10: Documentation & DevOps

| ID | Story | Type | Priority | Points | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|
| SW-104 | As Priya, I want `pip install sentinel-web` so I can install in one command | Technical Debt | Must Have | 5 | SW-089 | GIVEN Python 3.11+, WHEN `pip install sentinel-web`, THEN `sentinel` on PATH |
| SW-105 | As Taylor, I want architecture documentation so I understand module interfaces before writing plugins | Technical Debt | Should Have | 5 | — | Covers: architecture overview, module contracts, PluginBase API, config schema, contribution guide |
| SW-106 | As Carlos, I want user documentation (all CLI commands with examples) so I can train my team | Technical Debt | Should Have | 5 | SW-089 | Covers: installation, quickstart, all commands, config reference, report interpretation |
| SW-107 | As Taylor, I want a developer setup guide so new contributors can build and test quickly | Technical Debt | Should Have | 3 | — | Covers: Python venv setup, dependency install, running tests, project structure |
| SW-108 | As Jordan, I want release automation so versions are tagged and published consistently | Technical Debt | Should Have | 3 | SW-104 | GitHub Actions: on tag push → build, test, publish to PyPI |
| SW-109 | As Taylor, I want contribution guide (PR process, code style, commit conventions) so community contributions are consistent | Technical Debt | Could Have | 2 | — | CONTRIBUTING.md with PR template, code style (black/isort), commit message convention |

**Epic 10 Total:** 6 stories | 23 points

---

### Backlog Summary

| Epic | Stories | Points | Must Have | Should Have | Could Have |
|---|---|---|---|---|---|
| 1. Crawler Engine | 17 | 64 | 11 | 6 | 0 |
| 2. Parser Engine | 14 | 39 | 9 | 5 | 0 |
| 3. Indexer & Storage | 10 | 52 | 7 | 2 | 1 |
| 4. Analyzer — SEO | 8 | 26 | 5 | 2 | 1 |
| 4b. Analyzer — Security | 6 | 22 | 3 | 3 | 0 |
| 4c. Analyzer — Integrity/Historical/Link | 8 | 23 | 4 | 4 | 0 |
| 4d. Analyzer — Framework | 6 | 17 | 6 | 0 | 0 |
| 5. Reporter Engine | 8 | 25 | 6 | 2 | 0 |
| 6. Graph Engine | 5 | 24 | 0 | 4 | 1 |
| 7. Plugin System | 6 | 34 | 1 | 4 | 1 |
| 8. CLI & Configuration | 8 | 25 | 4 | 4 | 0 |
| 9. Testing & Quality | 7 | 34 | 2 | 5 | 0 |
| 10. Documentation & DevOps | 6 | 23 | 1 | 4 | 1 |
| **TOTAL** | **109** | **428** | **59** | **45** | **5** |

**MVP Scope (Must Have):** 59 stories | ~228 points | Sprints 1–4
**v1.0 Scope (Must + Should Have):** 104 stories | ~416 points | Sprints 1–11
**v2 Deferred (Could Have):** 5 stories | ~12 points | Post-release

---

## 2. Sprint Plan & Milestone Breakdown

### 2.1 Milestone Overview

```
SPRINT:  1    2    3    4    5    6    7    8    9   10   11   12
        |----|----|----|----|----|----|----|----|----|----|----|----|
         <---- MVP ----><-------- v1.0 FEATURES --------><--HARDEN-->
         Milestone 1          Milestone 2            Milestone 3
         "First Light"        "Full Arsenal"         "Ship Ready"
```

---

### Milestone 1: MVP — "First Light" (Sprints 1–4, Weeks 1–8)

**Goal:** Crawl a single website, run basic SEO analysis, generate an HTML report.

**Demo:** `sentinel crawl https://example.com` → HTML report with findings.

#### Sprint 1: Foundation (Weeks 1–2)

**Focus:** Project setup, data layer, URL infrastructure

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-032 | SQLite persistence of all objects | 8 | Dev 1 |
| SW-040 | WAL mode for SQLite | 2 | Dev 1 |
| SW-035 | Transactional commits (Page+Links+Resources) | 5 | Dev 1 |
| SW-002 | URL normalization pipeline | 5 | Dev 2 |
| SW-007 | URL deduplication (in-memory set) | 3 | Dev 2 |
| SW-097 | pytest unit test framework | 3 | Dev 3 |
| SW-104 | pip packaging scaffold | 5 | Dev 4 |
| **Sprint Total** | | **31 pts** | |

**Deliverable:** Database connection working, URL normalization tested, pip-installable skeleton.

**Risk flags:** None — foundation sprint.

#### Sprint 2: Crawler Core (Weeks 3–4)

**Focus:** HTTP crawling engine — fetch, schedule, respect robots

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-001 | HTTP GET crawling (httpx) | 5 | Dev 1 |
| SW-005 | Configurable concurrent workers (async semaphore) | 5 | Dev 1 |
| SW-006 | Configurable request timeouts | 2 | Dev 1 |
| SW-004 | Crawl depth + max pages limits | 3 | Dev 1 |
| SW-009 | Robots.txt compliance | 5 | Dev 2 |
| SW-008 | Redirect loop detection | 3 | Dev 2 |
| SW-016 | No-JS guarantee (parsing only) | 1 | Dev 2 |
| SW-010 | Retry logic for transient errors | 5 | Dev 1 |
| SW-003 | Same-domain-only scoping | 3 | Dev 2 |
| **Sprint Total** | | **32 pts** | |

**Deliverable:** Crawler fetches pages, respects robots.txt, handles redirects.

**Risk flags:** httpx async complexity — spike early in sprint if unfamiliar.

#### Sprint 3: Parser + Indexer (Weeks 5–6)

**Focus:** HTML parsing, data extraction, Whoosh search index

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-018 | `<title>` extraction | 2 | Dev 2 |
| SW-019 | Meta description extraction | 2 | Dev 2 |
| SW-020 | Visible text extraction | 3 | Dev 2 |
| SW-021 | `<a href>` link extraction | 3 | Dev 2 |
| SW-022 | `<script>` extraction (inline + src) | 3 | Dev 2 |
| SW-026 | SHA-256 DOM hash | 2 | Dev 2 |
| SW-027 | SHA-256 page hash | 2 | Dev 2 |
| SW-028 | Lenient HTML parsing | 5 | Dev 2 |
| SW-029 | Relative→absolute URL resolution | 3 | Dev 2 |
| SW-030 | Hidden element detection | 5 | Dev 2 |
| SW-033 | Whoosh full-text search index | 8 | Dev 1 |
| SW-034 | Duplicate URL rejection | 3 | Dev 1 |
| SW-038 | Snapshot creation per page | 3 | Dev 1 |
| SW-041 | Query API for sessions/pages/findings | 5 | Dev 1 |
| **Sprint Total** | | **49 pts** | |

**Deliverable:** End-to-end flow: crawl → parse → store → search.

**Risk flags:** Heavy parser sprint; Dev 2 at 30 pts solo — Lead should pair on SW-028 and SW-030.

#### Sprint 4: Basic Analysis + Report (Weeks 7–8)

**Focus:** SEO analyzer (top rules), HTML reporter, CLI crawl command — MVP INTEGRATION

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-064 | Analyzer dispatcher framework | 5 | Dev 3 |
| SW-065 | Deterministic findings guarantee | 3 | Dev 3 |
| SW-066 | Evidence in every finding | 2 | Dev 3 |
| SW-067 | Severity levels | 2 | Dev 3 |
| SW-068 | Skip error pages (HTTP >=400) | 2 | Dev 3 |
| SW-042 | Missing title detection | 2 | Dev 3 |
| SW-043 | Missing description detection | 2 | Dev 3 |
| SW-044 | Keyword stuffing detection | 5 | Dev 3 |
| SW-045 | Hidden content detection | 5 | Dev 3 |
| SW-070 | HTML report generation (Jinja2) | 5 | Dev 4 |
| SW-073 | Executive summary + risk score in report | 3 | Dev 4 |
| SW-074 | Weighted risk score calculation | 3 | Dev 4 |
| SW-075 | Findings sorted + grouped | 3 | Dev 4 |
| SW-076 | XSS sanitization | 2 | Dev 4 |
| SW-089 | `sentinel crawl <url>` CLI command | 5 | Dev 4 |
| SW-095 | YAML config file support | 5 | Lead |
| **Sprint Total** | | **54 pts** | |

**Deliverable:** **MVP DEMO** — `sentinel crawl https://example.com` produces HTML report with SEO findings.

**Milestone 1 Gate:** Must pass before proceeding to Sprint 5.

---

### Milestone 2: v1.0 — "Full Arsenal" (Sprints 5–9, Weeks 9–18)

**Goal:** Complete all analyzers, all report formats, CLI commands, cross-platform.

#### Sprint 5: Full SEO + Remaining Parser (Weeks 9–10)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-046 | Hidden link detection | 3 | Dev 3 |
| SW-047 | Spam anchor text detection | 3 | Dev 3 |
| SW-048 | Duplicate content detection | 5 | Dev 3 |
| SW-049 | Missing viewport detection | 1 | Dev 3 |
| SW-023 | `<img>` extraction | 2 | Dev 2 |
| SW-024 | `<link rel="stylesheet">` extraction | 2 | Dev 2 |
| SW-025 | JSON-LD extraction | 3 | Dev 2 |
| SW-031 | All `<meta>` tag extraction | 2 | Dev 2 |
| SW-069 | Analyzer failure isolation | 3 | Dev 3 |
| **Sprint Total** | | **24 pts** | |

**Deliverable:** SEO analysis complete (all 8 rules).

**Risk flags:** Light sprint — good time for Dev 2 and Dev 3 to start cross-training.

#### Sprint 6: Security Analyzer (Weeks 11–12)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-050 | Obfuscated JS detection | 5 | Dev 3 |
| SW-051 | Base64 payload detection | 5 | Dev 3 |
| SW-052 | Hidden iframe detection | 3 | Dev 3 |
| SW-053 | Suspicious redirect detection | 3 | Dev 3 |
| SW-054 | Suspicious inline event detection | 3 | Dev 3 |
| SW-055 | Mixed content detection | 3 | Dev 3 |
| SW-098 | Test fixtures (seo_spam, security_obfuscated) | 5 | Dev 3 |
| **Sprint Total** | | **27 pts** | |

**Deliverable:** Security analysis complete (all 6 rules) with test fixtures.

#### Sprint 7: Integrity + Historical (Weeks 13–14)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-056 | DOM hash comparison | 3 | Dev 3 |
| SW-057 | Content hash comparison | 3 | Dev 3 |
| SW-058 | Title change detection | 2 | Dev 3 |
| SW-059 | HTTP status change detection | 2 | Dev 3 |
| SW-060 | Zero findings on first crawl | 1 | Dev 3 |
| SW-036 | Schema migration framework | 5 | Dev 1 |
| SW-037 | Version history per URL | 5 | Dev 1 |
| SW-014 | Incremental crawling | 8 | Dev 1 |
| SW-015 | Crawl resume | 8 | Dev 1 |
| SW-011 | Cookie-based auth | 3 | Dev 1 |
| SW-012 | HTTP Basic Auth | 2 | Dev 1 |
| SW-013 | Bearer token auth | 2 | Dev 1 |
| SW-017 | Configurable User-Agent | 1 | Dev 1 |
| **Sprint Total** | | **45 pts** | |

**Deliverable:** Change detection working; authenticated crawling supported.

**Risk flags:** Heavy sprint for Dev 1 (29 pts) — Lead should pair on SW-014 and SW-015.

#### Sprint 8: Link Analysis + Graph + Remaining CLI (Weeks 15–16)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-061 | Internal/external link classification + orphan detection | 5 | Dev 2 |
| SW-062 | Broken link detection | 5 | Dev 2 |
| SW-063 | Excessive external link detection | 2 | Dev 2 |
| SW-078 | Site graph | 8 | Dev 2 |
| SW-079 | Resource graph | 5 | Dev 2 |
| SW-080 | Domain graph | 5 | Dev 2 |
| SW-082 | Inbound link query | 3 | Dev 2 |
| SW-090 | `sentinel crawl-file` | 3 | Dev 4 |
| SW-092 | `sentinel report` | 3 | Dev 4 |
| SW-093 | `sentinel sessions` | 2 | Dev 4 |
| SW-094 | `sentinel version` | 1 | Dev 4 |
| **Sprint Total** | | **42 pts** | |

**Deliverable:** Link analysis + graph engine complete; all CLI commands working.

#### Sprint 9: Full Reporter + Config (Weeks 17–18)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-071 | JSON report generation | 3 | Dev 4 |
| SW-072 | Markdown report generation | 3 | Dev 4 |
| SW-077 | Statistics + timeline + config in reports | 3 | Dev 4 |
| SW-096 | CLI flags override config | 3 | Dev 4 |
| SW-091 | `sentinel search` command | 3 | Dev 4 |
| SW-081 | GraphML export | 3 | Dev 2 |
| SW-099 | Integration tests (pipeline stages) | 8 | Dev 3 |
| **Sprint Total** | | **26 pts** | |

**Deliverable:** **v1.0 FEATURE COMPLETE** — all format reports, all CLI commands, config system.

**Milestone 2 Gate:** All 104 Must + Should Have stories complete. Feature freeze.

---

### Milestone 3: Hardening & Ship — "Ship Ready" (Sprints 10–12, Weeks 19–24)

**Goal:** Production quality, test coverage, documentation, release.

#### Sprint 10: Plugin System (Weeks 19–20)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-083 | PluginBase interface | 8 | Dev 3 |
| SW-084 | Subprocess isolation | 8 | Dev 3 |
| SW-085 | Filesystem plugin discovery | 5 | Dev 3 |
| SW-086 | Plugin constraints (read-only) | 5 | Dev 3 |
| SW-087 | Version compatibility declaration | 3 | Dev 3 |
| SW-088 | Code signature validation | 5 | Dev 3 |
| SW-039 | StorageBackend protocol abstraction | 8 | Dev 1 |
| **Sprint Total** | | **42 pts** | |

**Deliverable:** Plugin system operational; storage abstraction in place.

#### Sprint 11: Testing & Quality (Weeks 21–22)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-100 | Performance benchmarks | 5 | Dev 3 |
| SW-101 | Cross-platform CI | 5 | Dev 4 |
| SW-102 | Coverage enforcement gates | 5 | Dev 3 |
| SW-103 | Malformed HTML edge case tests | 3 | Dev 2 |
| SW-105 | Architecture documentation | 5 | Dev 4 |
| SW-107 | Developer setup guide | 3 | Dev 4 |
| **Sprint Total** | | **26 pts** | |

**Deliverable:** CI green on all 3 platforms; coverage targets met.

#### Sprint 12: Docs & Release (Weeks 23–24)

| Story | Description | Points | Assignee |
|---|---|---|---|
| SW-106 | User documentation (all CLI commands) | 5 | Dev 4 |
| SW-108 | Release automation (GitHub Actions → PyPI) | 3 | Dev 4 |
| SW-109 | Contribution guide | 2 | Dev 4 |
| — | Final QA / bug bash | 8 | ALL |
| — | Release candidate testing | 5 | ALL |
| — | v1.0 release | — | Lead |
| **Sprint Total** | | **23 pts** | |

**Deliverable:** **v1.0 SHIPPED** — pip-installable, documented, tested, released.

---

### 2.2 Sprint Velocity Projection

| Sprint | Target Points | Focus | Cumulative |
|---|---|---|---|
| 1 | 31 | Foundation | 31 |
| 2 | 32 | Crawler Core | 63 |
| 3 | 49 | Parser + Indexer | 112 |
| 4 | 54 | MVP Integration | 166 |
| 5 | 24 | Full SEO | 190 |
| 6 | 27 | Security Analyzer | 217 |
| 7 | 45 | Integrity + History | 262 |
| 8 | 42 | Link + Graph + CLI | 304 |
| 9 | 26 | Full Reporter | 330 |
| 10 | 42 | Plugin System | 372 |
| 11 | 26 | Testing & Quality | 398 |
| 12 | 23 | Docs & Release | 421 |

**Average velocity:** 35 points/sprint (range: 23–54)

---

## 3. Resource Allocation

### 3.1 Team Composition

| Role | Alias | Skills | Primary Modules | Secondary |
|---|---|---|---|---|
| Senior Backend Developer | **Dev 1** | Python, httpx, asyncio, SQLite, performance | Crawler, Indexer | Storage, CLI |
| Backend Developer | **Dev 2** | Python, lxml/BS4, data structures, graph algorithms | Parser, Graph Engine | Analyzer (Link) |
| Security/QA Engineer | **Dev 3** | Python, security analysis, pytest, CI/CD | Analyzer (SEO/Security/Integrity/Historical), Plugin System, Testing | — |
| Full-Stack Developer | **Dev 4** | Python, Jinja2, CLI/argparse, docs, pip packaging | Reporter, CLI, Documentation | DevOps |
| Tech Lead / Architect | **Lead** | All of above + architecture, code review, risk management | Architecture decisions, integration, code review, config system | All modules |

**Assumptions:**
- 2-week sprints, 10 working days
- 70% allocation to development: ~28 dev-hours per person per week (56 per sprint)
- 30% reserved for meetings, code review, design, admin overhead

### 3.2 Sprint Allocation Matrix

#### Sprint 1: Foundation

| Person | Stories | Est. Hours | Risk Flags |
|---|---|---|---|
| Dev 1 | SW-032, SW-040, SW-035 | 42h | SQLite schema design needs Lead review |
| Dev 2 | SW-002, SW-007 | 22h | URL normalization edge cases — consult RFC 3986 |
| Dev 3 | SW-097 | 8h | — |
| Dev 4 | SW-104 | 14h | pip packaging first-time setup |
| Lead | Architecture review, schema approval, config scaffold | 28h | — |

#### Sprint 2: Crawler Core

| Person | Stories | Est. Hours | Risk Flags |
|---|---|---|---|
| Dev 1 | SW-001, SW-005, SW-006, SW-004, SW-010 | 56h | ⚠️ async HTTP concurrency — spike day 1 |
| Dev 2 | SW-009, SW-008, SW-016, SW-003 | 33h | robots.txt RFC 9309 compliance |
| Dev 3 | Begin reading analyzer codebase; pair on SW-010 | 20h | — |
| Dev 4 | Jinja2 template scaffolding for Reporter | 20h | — |
| Lead | Review async architecture; unblock Dev 1 | 28h | ⚠️ Design review of semaphore concurrency model |

#### Sprint 3: Parser + Indexer

| Person | Stories | Est. Hours | Risk Flags |
|---|---|---|---|
| Dev 1 | SW-033, SW-034, SW-038, SW-041 | 53h | Whoosh schema optimization |
| Dev 2 | SW-018, SW-019, SW-020, SW-021, SW-022, SW-026, SW-027, SW-028, SW-029, SW-030 | 65h | ⚠️ **Overloaded** — Lead pair on SW-028, SW-030 |
| Dev 3 | Begin analyzer framework prototype | 28h | — |
| Dev 4 | CLI argument parser stub | 20h | — |
| Lead | Pair with Dev 2; Indexer transaction logic review | 28h | ⚠️ Lenient parser edge case review |

#### Sprint 4: MVP Integration

| Person | Stories | Est. Hours | Risk Flags |
|---|---|---|---|
| Dev 1 | Integration support | 20h | — |
| Dev 2 | Integration support; parser bug fixes | 20h | — |
| Dev 3 | SW-064, SW-065, SW-066, SW-067, SW-068, SW-042, SW-043, SW-044, SW-045 | 63h | ⚠️ **Overloaded** — 9 stories, 28 pts |
| Dev 4 | SW-070, SW-073, SW-074, SW-075, SW-076, SW-089 | 60h | ⚠️ **Overloaded** — CLI integration risk |
| Lead | SW-095, SW-096; end-to-end integration testing; MVP demo prep | 40h | ⚠️ **Critical path** — integration week |

**Sprint 4 Risk Mitigation:** Reduce scope if velocity insufficient:
- *Drop to Could Have:* SW-046 (hidden links) → Sprint 5
- *Simplify:* SW-044 (keyword stuffing) — start with basic frequency count, refine later

#### Sprint 5: Full SEO

| Person | Stories | Est. Hours | Risk Flags |
|---|---|---|---|
| Dev 1 | Auth stories (SW-011, SW-012, SW-013) prep | 20h | — |
| Dev 2 | SW-023, SW-024, SW-025, SW-031 | 25h | — |
| Dev 3 | SW-046, SW-047, SW-048, SW-049, SW-069 | 42h | — |
| Dev 4 | Report polish; JSON/MD reporter prep | 28h | — |
| Lead | Code review; sprint retrospective actions | 28h | — |

#### Sprint 6–9: (See sprint tables above — allocation follows assignment column)

#### Sprint 10–12: (See sprint tables above)

### 3.3 Bus Factor / Cross-Training Matrix

| Module | Primary | Backup | Knowledge Level |
|---|---|---|---|
| Crawler | Dev 1 | Lead | Lead reviewed architecture |
| Parser | Dev 2 | Lead | Lead paired on SW-028, SW-030 |
| Indexer | Dev 1 | Dev 3 | Dev 3 reads Indexer code during Sprint 3 |
| Analyzer (SEO/Security) | Dev 3 | Lead | Lead reviews all analyzer design |
| Analyzer (Integrity/Historical) | Dev 3 | Dev 1 | Overlaps with Indexer |
| Reporter | Dev 4 | Lead | Lead reviews template design |
| Graph Engine | Dev 2 | Dev 1 | Similar data-structure skills |
| Plugin System | Dev 3 | Dev 1 | Subprocess/multiprocessing overlap |
| CLI | Dev 4 | Dev 1 | Dev 1 built CLI stubs |
| Testing | Dev 3 | ALL | Everyone writes tests for their modules |
| DevOps/Docs | Dev 4 | Dev 3 | CI configured by Dev 4, maintained by Dev 3 |

**Target:** Bus factor >= 2 for every module by Sprint 9.

---

## 4. Risk Register

| ID | Risk | Probability | Impact | Mitigation | Contingency |
|---|---|---|---|---|---|
| R-001 | SQLite contention with concurrent writes | Medium | High | WAL mode enabled from Sprint 1; retry-on-locked logic in Indexer | Fall back to serial writes if contention degrades >10% |
| R-002 | Whoosh index corruption on crash | Low | High | Periodic index commits; integrity check on startup; rebuild from SQLite as last resort | Document manual index rebuild procedure |
| R-003 | Scope creep toward SaaS features | Medium | Medium | Strict milestone gates; "Could Have" stories deferred to v2; Lead enforces backlog discipline | If stakeholder pressure: create v2 roadmap document to redirect |
| R-004 | Target websites block crawler (rate limiting, IP ban) | High | Low | Configurable delays; User-Agent rotation; robots.txt compliance; polite defaults | Proxy support (v2 feature, could pull forward if critical) |
| R-005 | Plugin subprocess communication overhead | Low | Medium | Profile serialization early (Sprint 10); use `pickle` protocol 5 for speed; batch documents when possible | If >500ms overhead: move to in-process with restricted import whitelist |
| R-006 | Cross-platform compatibility issues | Medium | Medium | CI on all 3 platforms from Sprint 1; avoid platform-specific calls; test on real hardware monthly | Document known platform limitations; prioritize Linux if Windows/macOS blocks release |
| R-007 | Malformed HTML edge cases cause parser hang | Low | Medium | Lenient parser + input size limits (1MB per page); streaming parse for large docs | Timeout wrapper around parse(); skip + log pages that exceed limit |
| R-008 | Team member unavailability (>2 weeks) | Medium | High | Cross-training program; bus factor >=2 for all modules by Sprint 9; documentation required for all modules | Rebalance sprint allocation; reduce scope; extend timeline if >1 person out |
| R-009 | httpx async complexity causes concurrency bugs | Medium | Medium | Spike day 1 of Sprint 2; simple sequential mode as fallback; extensive logging | Ship v1 with serial crawl if async unstable; mark concurrent as experimental |
| R-010 | Performance targets missed (throughput, memory) | Low | High | Benchmark from Sprint 2; profile hot paths; SQLite query optimization | Accept lower throughput for v1; document as known limitation; prioritize in v1.1 |
| R-011 | Dependency version conflicts (httpx, lxml, whoosh) | Low | Medium | Pin dependency versions; use `pip freeze` in CI; test against minimum supported versions | Vendor critical dependencies if unresolvable |
| R-012 | Insufficient test coverage finds bugs late | Low | High | Coverage enforcement from Sprint 3; integration tests from Sprint 9; bug bash in Sprint 12 | Extend Sprint 12 by 1 week for fixes; ship v1.0.1 within 2 weeks |

---

## 5. Definition of Done

### 5.1 Sprint-Level Definition of Done

Every story is **Done** when:

- [ ] Code implemented and self-reviewed
- [ ] Code reviewed by at least 1 peer (Lead for architecture-critical stories)
- [ ] Unit tests pass (all platforms if applicable)
- [ ] Acceptance criteria verified (Given/When/Then scenarios pass)
- [ ] Code coverage meets module target (enforced from Sprint 11)
- [ ] No P0 (blocker) or P1 (critical) bugs introduced
- [ ] Documentation updated (docstrings, architecture docs if interface changed)
- [ ] Code merged to `main` branch
- [ ] Story closed in backlog tracker

### 5.2 Milestone-Level Definition of Done

#### Milestone 1: MVP (Sprint 4)

- [ ] `sentinel crawl https://example.com` completes end-to-end
- [ ] HTML report generated with:
  - [ ] Executive summary
  - [ ] Risk score
  - [ ] SEO findings (missing title, missing description, keyword stuffing, hidden content)
  - [ ] Statistics (total pages, findings count)
- [ ] Crawler respects robots.txt, handles redirects, deduplicates URLs
- [ ] Parser extracts title, description, links, scripts, visible text
- [ ] Indexer persists to SQLite, indexes in Whoosh
- [ ] All unit tests pass on Linux
- [ ] Demo script documented

#### Milestone 2: v1.0 Feature Complete (Sprint 9)

- [ ] All 104 Must Have + Should Have stories complete
- [ ] **Crawler:** Full HTTP crawl, incremental, resume, auth (Cookie/Basic/Bearer), depth/scope control
- [ ] **Parser:** All extraction types (title, meta, links, scripts, images, styles, LD+JSON, hidden elements), lenient mode, hashes
- [ ] **Indexer:** SQLite persistence, Whoosh search, snapshots, migration framework, transactional integrity
- [ ] **Analyzer:** SEO (8 rules), Security (6 rules), Integrity, Historical, Link Analysis all working
- [ ] **Reporter:** HTML, JSON, Markdown formats; risk score; statistics; XSS-safe
- [ ] **Graph Engine:** Site, resource, domain graphs; inbound/outbound queries
- [ ] **CLI:** crawl, crawl-file, search, report, sessions, version all working
- [ ] **Config:** YAML file + CLI override with correct precedence
- [ ] Integration tests pass (Crawler+Parser, Indexer+Analyzer)
- [ ] All unit tests pass on Linux
- [ ] Feature freeze — no new features after this gate

#### Milestone 3: v1.0 Shipped (Sprint 12)

- [ ] **Plugin System:** PluginBase interface, subprocess isolation, discovery, version compatibility
- [ ] **StorageBackend:** Protocol defined; SQLite implementation complete
- [ ] **Testing:** Coverage targets met (Parser 95%, Analyzer 90%, Reporter 85%, Crawler 80%, Indexer 80%, Graph Engine 70%, Plugin System 70%)
- [ ] **Cross-platform:** All tests pass on Linux (x86_64, aarch64), Windows (x86_64), macOS (x86_64, arm64)
- [ ] **Performance:** Throughput >=5 pages/s; memory <=500MB on 10K-page crawl; search <=500ms P95
- [ ] **Documentation:**
  - [ ] User guide (installation, quickstart, all CLI commands, config reference)
  - [ ] Architecture documentation (module contracts, PluginBase API, data flow)
  - [ ] Developer setup guide
  - [ ] Contribution guide
- [ ] **Packaging:** `pip install sentinel-web` works on all supported platforms
- [ ] **Release:** GitHub release tagged; PyPI package published; release notes written
- [ ] **Bug Bash:** Sprint 12 bug bash complete; zero P0/P1 bugs
- [ ] **Exit Criteria:** All system-level acceptance criteria from SRS verified:
  - [ ] SYS-AC-01: `sentinel crawl` produces all 3 report formats
  - [ ] SYS-AC-02: Reports contain risk score, findings with evidence, recommendations
  - [ ] SYS-AC-03: Incremental crawl skips already-crawled pages
  - [ ] SYS-AC-04: SEO-spam test site produces expected finding types
  - [ ] SYS-AC-05: All tests pass on all supported platforms
  - [ ] SYS-AC-06: Documentation complete
  - [ ] SYS-AC-07: No critical defects in issue tracker

---

### Appendix A: Sample Sprint Ceremonies Schedule

| Ceremony | Duration | Frequency | Participants |
|---|---|---|---|
| Sprint Planning | 2 hours | Sprint start (Monday) | Full team |
| Daily Standup | 15 min | Daily | Full team |
| Backlog Refinement | 1 hour | Mid-sprint (Wednesday week 1) | Full team |
| Sprint Review / Demo | 1 hour | Sprint end (Friday week 2) | Full team + stakeholders |
| Sprint Retrospective | 1 hour | Sprint end (Friday week 2) | Full team |

### Appendix B: Communication Channels

| Channel | Purpose |
|---|---|
| GitHub Issues | Backlog, bugs, feature requests |
| GitHub Projects | Sprint board (To Do / In Progress / Review / Done) |
| Pull Requests | Code review, CI gate |
| Team Chat (Slack/Discord) | Daily coordination, blockers |
| Wiki / Notion | Architecture decisions, ADRs, onboarding |

---

*End of Agile-Sprint-Plan.md*
