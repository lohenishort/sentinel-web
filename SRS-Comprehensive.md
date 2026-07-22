# Software Requirements Specification (SRS) — Comprehensive

## Sentinel Web
### Enterprise Website Intelligence & Integrity Monitoring Platform

> **Enterprise Requirements Amendment (v2.0, authoritative):** The persona stories
> below remain valid domain acceptance criteria. Production deployment is now
> PostgreSQL + FastAPI + Redis + distributed workers + S3-compatible artifacts with
> tenant isolation, RBAC, audit, and observability. SQLite + filesystem remains the
> offline/local profile. Any legacy out-of-scope statement conflicting with this
> amendment is superseded.


| Field | Value |
|---|---|
| Document ID | SRS-SENTINEL-002 |
| Version | 1.0 |
| Status | Final |
| Classification | Internal Engineering |
| Author | Requirements Engineering Team |
| Based on | SRS-SENTINEL-001 v0.1 |

---

## Table of Contents

1. [User Persona Profiles](#1-user-persona-profiles)
2. [Functional Requirements — User Stories](#2-functional-requirements--user-stories)
3. [Non-Functional Requirements](#3-non-functional-requirements)

---

## 1. User Persona Profiles

### 1.1 Alex — Security Engineer

| Attribute | Detail |
|---|---|
| **Organization** | Mid-size digital agency (150 employees) |
| **Role** | Senior Security Engineer |
| **Experience** | 8 years in web security, CISSP certified |
| **Technical Level** | Expert — Python, Bash, SIEM tools, penetration testing |

**Goals & Motivations:**
Alex audits 40+ client WordPress and custom-CMS websites quarterly for unauthorized content modifications, SEO spam injections, and hidden malware payloads. His agency's reputation depends on catching compromises before clients notice. He needs a tool that produces courtroom-ready evidence, not just alerts.

**Pain Points:**
- Existing tools (Sucuri, Wordfence) require per-site installation and cloud dependency
- Manual inspection of source code across 40 sites takes 3-4 days per audit cycle
- Cannot share proprietary cloud-tool reports with clients who have NDAs with competitors
- No way to prove exactly *when* a page changed — only that it's different now

**Typical Workflow:**
1. Receives monthly audit schedule from account managers
2. Runs `sentinel crawl` against each client domain with Security + Integrity analyzers enabled
3. Reviews findings sorted by severity; prioritizes critical/high items
4. For confirmed compromises, uses Historical analyzer snapshots to timeline the attack
5. Exports HTML reports as client deliverables, JSON for internal ticketing
6. Archives crawl database for forensic retention

**Quote:** *"I don't need another dashboard telling me something's wrong. I need verifiable proof I can put in a report and hand to a client's legal team."*

---

### 1.2 Maria — SEO Specialist

| Attribute | Detail |
|---|---|
| **Organization** | E-commerce company (500 employees) |
| **Role** | SEO Manager |
| **Experience** | 6 years in technical SEO |
| **Technical Level** | Intermediate — comfortable with CLI, Google Search Console, Screaming Frog |

**Goals & Motivations:**
Maria manages SEO for a 50,000-page e-commerce site. After a 40% traffic drop traced to hidden spam links injected via a compromised plugin, she needs continuous monitoring of SEO health indicators — not just rankings, but structural integrity.

**Pain Points:**
- Commercial SEO crawlers (Ahrefs, Semrush) cost $200+/mo and don't detect hidden content
- Screaming Frog shows technical SEO but not malicious content
- No tool bridges the gap between "SEO audit" and "security audit"
- Post-compromise recovery requires proving to Google that malicious content has been removed

**Typical Workflow:**
1. Schedules weekly `sentinel crawl` of key landing pages (seed URLs = top 100 category pages)
2. Reviews SEO findings: missing titles, keyword stuffing, hidden content, spam anchors
3. Cross-references findings with Google Search Console manual actions
4. When a page is flagged, exports historical snapshots to show remediation timeline
5. Uses link analyzer to verify no orphan pages or broken internal links post-migration

**Quote:** *"My job is to make Google trust our site. When someone injects hidden casino links into our footer, I need to know before Google does."*

---

### 1.3 Jordan — Site Reliability Engineer

| Attribute | Detail |
|---|---|
| **Organization** | SaaS company (2,000 employees) |
| **Role** | Staff SRE |
| **Experience** | 10 years in infrastructure and reliability |
| **Technical Level** | Expert — Go, Python, Terraform, Kubernetes, monitoring stacks |

**Goals & Motivations:**
Jordan owns the integrity of the company's marketing site, docs site, and status page — collectively ~3,000 pages deployed via CI/CD. After a bad deploy replaced all `<title>` tags with placeholder text for 6 hours, Jordan wants automated post-deploy integrity verification integrated into the release pipeline.

**Pain Points:**
- Existing monitoring (Datadog, Pingdom) checks availability, not content correctness
- Canary deployments catch JS errors but not HTML structural regressions
- Manual spot-checking of 10-20 pages per deploy misses ~99% of pages
- Needs a tool that fits into GitHub Actions with exit codes and machine-readable output

**Typical Workflow:**
1. CI/CD pipeline triggers `sentinel crawl` against staging after deploy
2. Compares page hashes against previous production snapshot
3. If any page hash changed unexpectedly, pipeline fails with exit code 1
4. JSON report parsed by Slack bot; summary posted to #sre-alerts
5. Historical analyzer confirms which pages changed and what specifically changed

**Quote:** *"I need a content smoke test. If someone pushes a typo that nukes every page's meta description, I want the pipeline to fail before it hits prod."*

---

### 1.4 Sam — Digital Forensics Investigator

| Attribute | Detail |
|---|---|
| **Organization** | Independent consultancy (sole proprietor) |
| **Role** | Digital Forensics Investigator |
| **Experience** | 15 years in law enforcement and private forensics |
| **Technical Level** | Expert — evidence handling, chain of custody, reverse engineering |

**Goals & Motivations:**
Sam investigates website compromises for legal cases — intellectual property theft, defamation, corporate espionage. Clients hire him to prove what content appeared on a website at a specific date and who might be responsible. His reports must withstand cross-examination.

**Pain Points:**
- Wayback Machine snapshots are incomplete, unreliable, and not admissible as primary evidence
- Screenshots are easy to fake; needs cryptographic hashes
- Manual source-code comparison across dates is error-prone
- Needs audit log of every action the tool performed

**Typical Workflow:**
1. Receives case with target domain and date range of interest
2. Runs `sentinel crawl` with Historical analyzer to capture current state
3. If prior snapshots exist, compares current vs. historical using snapshot diff
4. Examines link graph for connections to known malicious domains
5. Exports findings with SHA-256 evidence hashes; includes full configuration snapshot in report
6. Produces JSON report as machine-verifiable evidence; HTML report for non-technical stakeholders

**Quote:** *"When I testify about what a website contained on March 15th, I need cryptographic proof — not a screenshot that anyone could have edited."*

---

### 1.5 Priya — Independent Developer / Site Owner

| Attribute | Detail |
|---|---|
| **Organization** | Solo entrepreneur — personal blog + small e-commerce |
| **Role** | Developer, designer, marketer, CEO |
| **Experience** | 3 years in web development |
| **Technical Level** | Intermediate — comfortable with terminal, HTML/CSS, basic Python |

**Goals & Motivations:**
Priya runs a WordPress blog with 200 articles and a WooCommerce store with 50 products. She's been hacked twice — once with pharma spam injected into old posts, once with a credit card skimmer on checkout. She can't afford Sucuri's $199/year plan and doesn't trust free cloud scanners with her site data.

**Pain Points:**
- Free online scanners only check the homepage
- WordPress security plugins slow down her site
- Can't tell if a "weird" page is a hack or just a plugin update
- No way to prove to her host that the compromise is on their side

**Typical Workflow:**
1. Downloads and installs Sentinel Web via `pip install sentinel-web`
2. Runs `sentinel crawl https://herblog.com` on her laptop weekly
3. Reviews the HTML report — looks for red "critical" or orange "high" findings
4. Checks historical snapshots to see if suspicious pages are new or changed
5. If clean, archives the report; if not, sends JSON findings to her developer friend

**Quote:** *"I just want to know if my site is clean. I don't need enterprise features — I need something that runs on my laptop and tells me the truth."*

---

### 1.6 Carlos — Agency Account Manager

| Attribute | Detail |
|---|---|
| **Organization** | Web design agency (30 employees) |
| **Role** | Account Manager — 25 retainer clients |
| **Experience** | 5 years in client services |
| **Technical Level** | Low — comfortable with basic CLI, needs readable reports for clients |

**Goals & Motivations:**
Carlos manages 25 client websites on monthly retainers. Each month he must deliver a "site health report" proving the agency is maintaining and monitoring their sites. Currently he manually runs 3 different tools and compiles screenshots into a PowerPoint. This takes 2 full days per month.

**Pain Points:**
- No single tool covers SEO + security + performance
- Clients don't understand technical jargon — needs simple red/yellow/green reports
- Can't batch-process all 25 sites; must do them one at a time
- Manual report assembly is error-prone and unbillable

**Typical Workflow:**
1. Maintains a `urls.txt` file with all 25 client site URLs
2. First of each month, runs `sentinel crawl-file urls.txt` in batch mode
3. For each client, generates a branded HTML report with executive summary
4. Emails reports to clients; uses risk score to prioritize follow-ups
5. Archives JSON reports for month-over-month comparison

**Quote:** *"My clients don't care about keyword density. They care about 'is my site healthy — yes or no?' and 'what do I need to fix?'"*

---

### 1.7 Taylor — Open Source Maintainer / Plugin Developer

| Attribute | Detail |
|---|---|
| **Organization** | Independent open source contributor |
| **Role** | Plugin developer + core contributor |
| **Experience** | 7 years in Python open source |
| **Technical Level** | Expert — Python, package distribution, API design |

**Goals & Motivations:**
Taylor maintains a popular SEO auditing library and wants to build a Sentinel Web plugin that integrates their keyword analysis algorithms. They also want to contribute performance improvements to the core crawler.

**Pain Points:**
- Most platform plugin APIs are undocumented or unstable
- Plugin sandboxing is often absent — one bad plugin can crash the host
- Plugin discovery is manual and fragile
- No clear version compatibility contract between plugins and host

**Typical Workflow:**
1. Reads architecture docs and PluginBase interface spec
2. Scaffolds a plugin file implementing `initialize()` / `analyze()` / `metadata()` / `version()`
3. Places plugin in `~/.sentinel-web/plugins/`
4. Adds plugin directory to `sentinel_web.yaml` config
5. Runs `sentinel crawl` — observes plugin loading in logs
6. Iterates on analyzer logic; tests against seeded test sites
7. Publishes plugin to PyPI; submits PR to Sentinel Web plugin registry

**Quote:** *"I don't want to fork the project just to add one analyzer. Give me a stable interface, sandbox my code, and let me ship."*

---

### 1.8 Riley — QA / Test Engineer

| Attribute | Detail |
|---|---|
| **Organization** | Enterprise web platform (5,000 employees) |
| **Role** | Senior QA Engineer |
| **Experience** | 9 years in test automation |
| **Technical Level** | Expert — Selenium, Playwright, pytest, CI/CD pipelines |

**Goals & Motivations:**
Riley's team manages a corporate website with 10,000+ pages deployed weekly. Every deploy must pass a suite of automated checks — visual regression, link checking, SEO validation, accessibility. They currently run 6 separate tools with incompatible output formats.

**Pain Points:**
- No single CLI tool validates SEO + security + integrity in one pass
- Link checkers don't also report *what* the broken link's anchor text was
- Test result parsing requires custom scripts for each tool's output format
- Can't integrate with pytest natively

**Typical Workflow:**
1. Configures Sentinel Web as a pytest fixture — crawls staging after deploy
2. Asserts zero critical/high findings in JSON output
3. Asserts page count matches expected sitemap count
4. Asserts all internal links resolve (no orphans, no broken)
5. Fails the pipeline with detailed JSON report if any assertion fails

**Quote:** *"I don't need another web UI. Give me exit codes, JSON output, and a CLI I can put in a Makefile. If `sentinel crawl` exits 0, staging is clean."*

---

### Persona Summary Matrix

| Persona | Primary Analyzers Used | Report Format | Cadence | Technical Level |
|---|---|---|---|---|
| Alex (Security) | Security, Integrity, Historical | HTML, JSON | Monthly | Expert |
| Maria (SEO) | SEO, Link Analysis, Historical | HTML, MD | Weekly | Intermediate |
| Jordan (SRE) | Integrity, Historical | JSON | Per-deploy | Expert |
| Sam (Forensics) | Historical, Security, Link Analysis | JSON, MD | Per-case | Expert |
| Priya (Solo Dev) | SEO, Security, Integrity | HTML | Weekly | Intermediate |
| Carlos (Agency) | All | HTML | Monthly | Low |
| Taylor (Plugin Dev) | Plugin system | JSON | Ad-hoc | Expert |
| Riley (QA) | All | JSON | Per-deploy | Expert |

---

## 2. Functional Requirements — User Stories

### EPIC 1: Crawler Engine

#### Domain & URL Management

**SW-001** — As Alex (Security Engineer), I want the crawler to fetch pages via HTTP GET so that I can passively analyze websites without modifying them.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a valid HTTPS URL, WHEN I run `sentinel crawl <url>`, THEN the crawler sends an HTTP GET request to that URL
  - GIVEN a URL with scheme other than http/https, WHEN the URL is normalized, THEN it is rejected with an error

**SW-002** — As Jordan (SRE), I want URLs normalized before crawling (lowercase host, remove fragment, sort query params) so that duplicate content is detected correctly.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `https://EXAMPLE.com/Page#section`, WHEN normalized, THEN the result is `https://example.com/Page`
  - GIVEN `https://example.com/page?a=1&b=2`, WHEN normalized, THEN query params are sorted alphabetically

**SW-003** — As Carlos (Agency Manager), I want the crawler to stay within the seed domain by default so that I don't accidentally crawl external sites when auditing a client domain.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN seed URL `https://client.com`, WHEN crawling with `same_domain_only: true`, THEN only URLs on `client.com` are crawled
  - GIVEN `same_domain_only: false` and `allowed_domains: [other.com]`, THEN `other.com` pages are also crawled

**SW-004** — As Jordan (SRE), I want to configure maximum crawl depth so that I can scope crawls to top-level pages for faster post-deploy checks.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `--depth 2`, WHEN a page at depth 2 is crawled, THEN no links discovered on that page are queued
  - GIVEN `--max-pages 100`, WHEN 100 pages have been crawled, THEN crawling stops

#### Concurrency & Performance

**SW-005** — As Riley (QA Engineer), I want configurable concurrent workers (1-50) so that I can balance crawl speed against server load.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `--workers 10`, WHEN crawling a site, THEN up to 10 concurrent HTTP requests are active
  - GIVEN `--workers 1`, WHEN crawling, THEN requests are strictly sequential

**SW-006** — As Priya (Solo Dev), I want configurable request timeouts so that slow pages don't hang my crawl indefinitely.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `--timeout 5`, WHEN a page takes longer than 5 seconds to respond, THEN the crawler records a timeout error and continues

#### Duplicate & Redirect Handling

**SW-007** — As Alex (Security Engineer), I want the crawler to detect and avoid duplicate URLs so that I don't waste time analyzing the same page twice.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page with 10 links where 3 point to already-crawled URLs, WHEN the scheduler processes discovered links, THEN only 7 unique new URLs are queued

**SW-008** — As Maria (SEO Specialist), I want redirect loop detection so that infinite redirects don't stall my crawl.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a URL that redirects 15 times, WHEN max_redirects is 10, THEN the crawler stops following after 10 redirects and records an error

#### Robots.txt & Politeness

**SW-009** — As Priya (Solo Dev), I want the crawler to respect robots.txt by default so that I comply with website policies.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `robots_policy: comply`, WHEN crawling `example.com`, THEN the crawler fetches `robots.txt` and skips `Disallow` paths
  - GIVEN `--no-robots`, WHEN crawling, THEN robots.txt is ignored

**SW-010** — As Jordan (SRE), I want retry logic for transient HTTP errors (429, 502, 503, 504) so that temporary server issues don't produce false negatives.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page returns HTTP 503, WHEN `--retries 3`, THEN the crawler retries up to 3 times before recording an error
  - GIVEN a page returns HTTP 404, WHEN crawled, THEN it is NOT retried (not a transient error)

#### Authentication

**SW-011** — As Maria (SEO Specialist), I want to provide cookies for authenticated crawling so that I can audit pages behind login walls.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `--cookie session=abc123`, WHEN crawling, THEN the `Cookie: session=abc123` header is included in requests

**SW-012** — As Jordan (SRE), I want HTTP Basic Auth support so that I can crawl staging environments protected by .htaccess.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `--auth admin:pass`, WHEN crawling, THEN the `Authorization: Basic` header is included

**SW-013** — As Jordan (SRE), I want Bearer token support so that I can crawl API-protected pages.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `--bearer eyJhbG...`, WHEN crawling, THEN the `Authorization: Bearer` header is included

#### Resilience

**SW-014** — As Sam (Forensics Investigator), I want incremental crawling so that re-crawling a previously indexed site only fetches changed pages.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a site previously crawled with 500 pages, WHEN re-crawled with incremental mode, THEN only pages whose hashes differ from last snapshot are re-fetched

**SW-015** — As Alex (Security Engineer), I want to resume interrupted crawls so that a 10,000-page audit doesn't restart from zero after a network blip.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a crawl was interrupted after 5,000 pages, WHEN `--resume` is used, THEN crawling continues from the persisted URL queue

#### Safety Constraints

**SW-016** — As Alex (Security Engineer), I want a guarantee that the crawler never executes JavaScript from target websites so that I can safely audit potentially malicious sites.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page containing `<script>alert('xss')</script>`, WHEN crawled, THEN the script is extracted as text only; it is never executed

**SW-017** — As Alex (Security Engineer), I want configurable User-Agent string so that I can identify my crawler to target servers.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `--user-agent "SentinelWeb/1.0"`, WHEN crawling, THEN the User-Agent header is set to "SentinelWeb/1.0"

---

### EPIC 2: Parser Engine

**SW-018** — As Maria (SEO Specialist), I want the parser to extract the `<title>` element so that I can detect missing or duplicate titles across pages.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN HTML with `<title>My Page</title>`, WHEN parsed, THEN the Page object's title field is "My Page"
  - GIVEN HTML with no `<title>` tag, WHEN parsed, THEN the Page object's title field is None

**SW-019** — As Maria (SEO Specialist), I want the parser to extract `<meta name="description">` content so that SEO analysis can flag missing descriptions.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN HTML with `<meta name="description" content="Summary">`, WHEN parsed, THEN description is "Summary"

**SW-020** — As Priya (Solo Dev), I want the parser to extract all visible text (excluding script, style, noscript) so that keyword analysis and content hashing work correctly.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN HTML with visible text "Hello World" and `<script>console.log('hi')</script>`, WHEN visible text is extracted, THEN "Hello World" is included and `console.log('hi')` is NOT

**SW-021** — As Maria (SEO Specialist), I want the parser to extract all `<a href>` links with anchor text and rel attributes so that link analysis can detect broken links and spam anchors.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<a href="/about" rel="nofollow">About Us</a>`, WHEN parsed, THEN a Link object is created with target_url ending in "/about", anchor_text "About Us", and rel_attributes "nofollow"

**SW-022** — As Alex (Security Engineer), I want the parser to extract all `<script>` tags (both inline content and src URLs) so that the Security analyzer can detect obfuscated JavaScript.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<script src="/app.js"></script>`, WHEN parsed, THEN a Resource with resource_type "script" and url ending in "/app.js" is created
  - GIVEN `<script>var x=1;</script>`, WHEN parsed, THEN a Resource with content "var x=1;" is created

**SW-023** — As Alex (Security Engineer), I want the parser to extract all `<img>` tags with src and alt attributes so that I can detect broken images or suspicious image sources.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `<img src="/logo.png" alt="Logo">`, WHEN parsed, THEN a Resource with resource_type "image" is created

**SW-024** — As Maria (SEO Specialist), I want the parser to extract `<link rel="stylesheet">` URLs so that I can audit external stylesheet dependencies.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `<link rel="stylesheet" href="/style.css">`, WHEN parsed, THEN a Resource with resource_type "style" is created

**SW-025** — As Maria (SEO Specialist), I want the parser to extract `<script type="application/ld+json">` structured data so that SEO analysis can verify schema.org markup.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page with `<script type="application/ld+json">{"@type":"Article"}</script>`, WHEN parsed, THEN the JSON-LD content is extracted

**SW-026** — As Sam (Forensics Investigator), I want the parser to compute a SHA-256 hash of the raw DOM so that I have a cryptographic fingerprint of the exact HTML.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN two identical HTML documents, WHEN parsed, THEN both Page objects have the same dom_hash
  - GIVEN two HTML documents differing by one character, WHEN parsed, THEN dom_hash values differ

**SW-027** — As Sam (Forensics Investigator), I want the parser to compute a SHA-256 hash of (title + description + visible text) so that content changes are detectable even if HTML structure changes.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page where only a CSS class name changes but text is identical, WHEN parsed, THEN dom_hash differs but page_hash is unchanged

**SW-028** — As Riley (QA Engineer), I want the parser to handle malformed HTML without crashing so that real-world websites with invalid markup can still be analyzed.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN HTML with unclosed tags and nested errors, WHEN parsed (lenient mode), THEN the parser extracts as much valid data as possible without raising an exception

**SW-029** — As Maria (SEO Specialist), I want the parser to normalize relative URLs to absolute URLs using the page's base URL so that all links are resolvable.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN base URL `https://example.com/dir/` and relative link `../page`, WHEN normalized, THEN the target URL is `https://example.com/page`

**SW-030** — As Alex (Security Engineer), I want the parser to extract elements with hidden CSS attributes (display:none, visibility:hidden, opacity:0) so that the SEO analyzer can detect cloaked content.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<div style="display:none">hidden text</div>`, WHEN parsed, THEN the element and its text are captured for hidden content detection

**SW-031** — As Maria (SEO Specialist), I want the parser to extract all `<meta>` tags by name and property attributes so that I can audit Open Graph tags and other metadata.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `<meta property="og:title" content="Share Title">`, WHEN parsed, THEN the meta tag is extracted with property="og:title"

---

### EPIC 3: Indexer & Storage

**SW-032** — As Alex (Security Engineer), I want all Page, Link, Resource, Snapshot, Finding, and Report objects persisted to SQLite so that crawl data survives between sessions.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a crawl that produces 100 pages, WHEN the crawl completes, THEN 100 rows exist in the pages table

**SW-033** — As Priya (Solo Dev), I want full-text search via Whoosh so that I can find specific content across all crawled pages.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a crawl of a site containing the phrase "privacy policy", WHEN I run `sentinel search "privacy policy"`, THEN results include pages containing that phrase

**SW-034** — As Riley (QA Engineer), I want the indexer to reject duplicate normalized URLs within the same session so that storage is not wasted on duplicate content.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page has already been indexed under `https://example.com/page`, WHEN the same normalized URL is submitted again, THEN the indexer skips it

**SW-035** — As Jordan (SRE), I want transactional commits for related object groups (Page + Links + Resources) so that incomplete writes don't corrupt the database on crash.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a crash occurs while writing a Page and its Links, WHEN the database is reopened, THEN either both the Page and all its Links exist OR neither exists (no orphaned links)

**SW-036** — As Taylor (Plugin Developer), I want versioned schema migrations so that database upgrades between Sentinel Web versions are automatic and safe.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a database created with schema version 1, WHEN the application is upgraded to schema version 2, THEN migration scripts apply automatically and sequentially

**SW-037** — As Sam (Forensics Investigator), I want the indexer to maintain version history for each URL across sessions so that I can compare snapshots over time.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page was crawled in session 1 and session 2, WHEN querying snapshots for that URL, THEN two snapshot records exist with different timestamps

**SW-038** — As Alex (Security Engineer), I want a Snapshot created for every crawled page so that historical comparison works from the first crawl onward.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page is crawled, WHEN the indexer persists it, THEN a corresponding Snapshot row is created with the same content_hash and dom_hash

**SW-039** — As Taylor (Plugin Developer), I want an abstracted StorageBackend protocol so that future database backends (PostgreSQL, MySQL) can be added without modifying other modules.

- **Priority:** Could Have
- **Acceptance Criteria:**
  - GIVEN a new StorageBackend implementation, WHEN the Indexer is configured to use it, THEN all Page, Link, Resource, and Finding operations work without changes to Analyzer or Crawler

---

### EPIC 4: Analyzer Engine — SEO Detection

**SW-040** — As Maria (SEO Specialist), I want the SEO analyzer to detect missing `<title>` tags so that I can fix pages that won't rank well in search results.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page with no `<title>` tag, WHEN analyzed, THEN a finding with type "missing_title" and severity "high" is generated

**SW-041** — As Maria (SEO Specialist), I want the SEO analyzer to detect missing meta descriptions so that I can improve click-through rates from search results.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page with no `<meta name="description">`, WHEN analyzed, THEN a finding with type "missing_description" and severity "medium" is generated

**SW-042** — As Maria (SEO Specialist), I want keyword stuffing detection (any 4+ char word appearing >15x) so that I can identify over-optimized pages that risk Google penalties.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page where the word "cheap" appears 50 times in visible text, WHEN analyzed, THEN a finding with type "keyword_stuffing" and severity "medium" is generated
  - GIVEN a page where the word "the" appears 100 times, WHEN analyzed, THEN no finding is generated (common stop words excluded)
  - **Evidence:** Top 5 keywords with their counts

**SW-043** — As Alex (Security Engineer), I want hidden text detection (display:none, opacity:0, visibility:hidden, hidden attribute) so that I can find cloaked content used for spam or malware delivery.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<div style="display:none">buy cheap pills</div>`, WHEN analyzed, THEN a finding with type "hidden_content" and severity "high" is generated
  - **Evidence:** CSS/HTML excerpt of the hidden element

**SW-044** — As Alex (Security Engineer), I want hidden link detection so that links inside hidden containers are flagged as suspicious.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<div hidden><a href="http://spam.com">click</a></div>`, WHEN analyzed, THEN a finding with type "hidden_links" and severity "high" is generated

**SW-045** — As Maria (SEO Specialist), I want spam anchor text detection so that links with known spam keywords (buy, cheap, casino, pills, etc.) are flagged.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a link with anchor text "buy cheap viagra online", WHEN analyzed, THEN a finding with type "spam_anchor_text" and severity "medium" is generated

**SW-046** — As Carlos (Agency Manager), I want duplicate content detection so that pages with identical DOM hashes are reported as possible duplicate content issues.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN two different URLs with the same dom_hash, WHEN analyzed, THEN a finding with type "duplicate_content" and severity "high" is generated

**SW-047** — As Maria (SEO Specialist), I want the SEO analyzer to flag missing viewport meta tags so that mobile-unfriendly pages are identified.

- **Priority:** Could Have
- **Acceptance Criteria:**
  - GIVEN a page with no `<meta name="viewport">`, WHEN analyzed, THEN a finding with type "missing_viewport" and severity "info" is generated

---

### EPIC 4b: Analyzer Engine — Security Detection

**SW-048** — As Alex (Security Engineer), I want obfuscated JavaScript detection (`\x` escapes, `fromCharCode`, `atob()`, `escape()`) so that I can identify malicious scripts hidden through encoding.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<script>eval(atob('cGFzc3dvcmQ='))</script>`, WHEN analyzed, THEN findings are generated for both obfuscation AND base64
  - **Evidence:** Script source excerpt

**SW-049** — As Alex (Security Engineer), I want base64 payload detection in HTML so that encoded malicious content embedded directly in the page is identified.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a base64 string longer than 40 characters that decodes to executable JS, WHEN analyzed, THEN a finding with type "base64_payload" and severity "medium" is generated

**SW-050** — As Alex (Security Engineer), I want hidden iframe detection (width=0, height=0, display:none on iframe) so that drive-by download or clickjacking vectors are identified.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `<iframe style="width:0;height:0" src="http://evil.com">`, WHEN analyzed, THEN a finding with type "hidden_iframe" and severity "high" is generated

**SW-051** — As Alex (Security Engineer), I want suspicious redirect detection (`document.location`, `window.location`, `top.location` assignments) so that I can find scripts that redirect users to malicious sites.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `<script>document.location='http://evil.com'</script>`, WHEN analyzed, THEN a finding with type "suspicious_redirect" and severity "medium" is generated

**SW-052** — As Alex (Security Engineer), I want suspicious inline event detection (`onload`, `onerror`, `onclick` with JavaScript URLs) so that I can find event-handler-based attacks.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `<body onload="eval(atob('...'))">`, WHEN analyzed, THEN a finding with type "suspicious_inline_event" is generated

**SW-053** — As Jordan (SRE), I want mixed content detection (HTTPS page loading HTTP resources) so that I can identify pages that will trigger browser security warnings.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN an HTTPS page with `<script src="http://cdn.com/app.js">`, WHEN analyzed, THEN a finding with type "mixed_content" and severity "medium" is generated

---

### EPIC 4c: Analyzer Engine — Integrity, Historical & Link Analysis

**SW-054** — As Sam (Forensics Investigator), I want the integrity analyzer to compare the current DOM hash against a previous snapshot so that any HTML modification is detectable.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page whose dom_hash differs from its previous snapshot, WHEN analyzed, THEN a finding with type "dom_divergence" is generated

**SW-055** — As Jordan (SRE), I want the integrity analyzer to compare content hashes (page_hash) so that content changes are detected even when HTML structure is refactored.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page whose page_hash differs from its previous snapshot, WHEN analyzed, THEN a finding with type "content_divergence" and severity "medium" is generated

**SW-056** — As Jordan (SRE), I want the historical analyzer to detect title changes between snapshots so that I can catch accidental or malicious title modifications.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page whose title changed from "Home" to "Casino Online", WHEN historical analysis runs, THEN a finding with type "title_change" is generated

**SW-057** — As Jordan (SRE), I want the historical analyzer to detect HTTP status changes (especially 200→404 or 200→500) so that I can alert on pages that went down.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page whose HTTP status changed from 200 to 404, WHEN analyzed, THEN a finding with type "status_change" and severity "high" is generated

**SW-058** — As Sam (Forensics Investigator), I want the historical analyzer to produce zero findings when no previous snapshot exists so that first-time crawls don't generate false positives.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page with no previous snapshot, WHEN historical analysis runs, THEN zero findings are returned

**SW-059** — As Maria (SEO Specialist), I want internal link analysis that classifies links as internal/external and counts inbound links per page so that I can detect orphan pages.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a site where page B has zero inbound internal links, WHEN link analysis runs, THEN page B is flagged as an orphan page

**SW-060** — As Maria (SEO Specialist), I want broken link detection so that I can fix 404s and improve user experience and SEO.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a link pointing to a URL that returned HTTP 404, WHEN link analysis runs, THEN the link is flagged as broken

**SW-061** — As Alex (Security Engineer), I want excessive external link detection (>50 external links on one page) so that I can identify link farm or spam pages.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page with 75 external links, WHEN analyzed, THEN a finding with type "excessive_external_links" is generated

---

### EPIC 4d: Analyzer Engine — General Framework

**SW-062** — As Taylor (Plugin Developer), I want the analyzer dispatcher to execute each enabled analyzer against every page so that I can plug in custom analyzers without modifying the core.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `enabled_analyzers: [seo, security]`, WHEN a page is crawled, THEN both SEO and Security analyzers run against it
  - GIVEN `enabled_analyzers: [seo]`, WHEN a page is crawled, THEN the Security analyzer does NOT run

**SW-063** — As Sam (Forensics Investigator), I want deterministic findings so that running the same analysis twice on the same page produces identical results.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN the same Page object and configuration, WHEN analysis runs twice, THEN the same Finding[] array is produced both times (same count, types, severity, evidence)

**SW-064** — As Sam (Forensics Investigator), I want every Finding to include supporting evidence so that findings are verifiable and reportable.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a finding of type "keyword_stuffing", THEN the evidence field contains the specific keywords and their counts

**SW-065** — As Carlos (Agency Manager), I want findings assigned a severity level (critical, high, medium, low, info) so that reports can be prioritized.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a hidden iframe detection, THEN the finding's severity is "high"
  - GIVEN a missing viewport meta tag, THEN the finding's severity is "info"

**SW-066** — As Riley (QA Engineer), I want error pages (HTTP status >= 400) skipped by analyzers so that 404 pages don't generate meaningless SEO findings.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a page returned HTTP 404, WHEN analysis runs, THEN no SEO or Security findings are generated for that page

**SW-067** — As Taylor (Plugin Developer), I want analyzer failures to not abort the pipeline so that one bad plugin doesn't block the entire report.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a plugin that raises an exception during analyze(), WHEN the pipeline runs, THEN the error is logged, other analyzers continue, and the report is still generated

---

### EPIC 5: Reporter Engine

**SW-068** — As Carlos (Agency Manager), I want reports generated in HTML format so that I can send branded, readable reports to my clients.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a completed crawl session, WHEN `sentinel report` runs with `--formats html`, THEN a valid HTML5 file is created in the output directory
  - The HTML report renders correctly in a standard browser

**SW-069** — As Riley (QA Engineer), I want reports generated in JSON format so that CI/CD pipelines can programmatically parse and assert on findings.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a completed crawl session, WHEN `sentinel report` runs with `--formats json`, THEN a valid JSON file is created
  - `json.loads()` on the output file succeeds without errors

**SW-070** — As Priya (Solo Dev), I want reports generated in Markdown format so that I can read them in my editor or commit them to a git repository.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a completed crawl session, WHEN `sentinel report` runs with `--formats markdown`, THEN a valid Markdown file is created
  - The Markdown renders correctly on GitHub

**SW-071** — As Carlos (Agency Manager), I want every report to include an executive summary with risk score so that non-technical stakeholders get the bottom line immediately.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN any generated report, THEN it contains a 2-3 sentence executive summary and a risk score between 0.0 and 100.0

**SW-072** — As Carlos (Agency Manager), I want the risk score calculated as a weighted sum of finding severities so that more severe findings have a proportionally larger impact.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN 100 pages with 5 high-severity findings, THEN risk_score = (5×5)/(100×10)×100 = 2.5
  - GIVEN 0 findings, THEN risk_score = 0.0
  - GIVEN 1 critical finding on 1 page, THEN risk_score = 100.0

**SW-073** — As Alex (Security Engineer), I want findings sorted by severity (critical first) and grouped by analyzer so that the most important issues are immediately visible.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN findings of mixed severity, WHEN a report is generated, THEN critical findings appear before high, high before medium, etc.
  - Findings from the same analyzer are grouped together under that analyzer's heading

**SW-074** — As Alex (Security Engineer), I want all reporter output sanitized against XSS so that evidence text containing `<script>` tags doesn't execute in the browser.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a finding with evidence containing `<script>alert(1)</script>`, WHEN the HTML report is generated, THEN the script tag is HTML-escaped and does not execute

**SW-075** — As Carlos (Agency Manager), I want the report to include statistics (total pages, total findings, findings by severity, error count), a timeline, and configuration snapshot so that the report is self-contained and auditable.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a crawled session, WHEN the report is generated, THEN it includes: total_pages, total_findings, findings broken down by severity, session start/end/duration, and a JSON dump of active configuration

---

### EPIC 6: Graph Engine

**SW-076** — As Maria (SEO Specialist), I want a site graph showing page-to-page internal links so that I can visualize site structure and detect orphan pages.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a crawled site with 3 interconnected pages, WHEN `get_outbound(page_id)` is called, THEN all outgoing internal links from that page are returned

**SW-077** — As Alex (Security Engineer), I want a resource graph showing which pages load which scripts, stylesheets, and images so that I can trace malicious resource inclusions.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a page loading `script.js` and `style.css`, WHEN resource graph is queried, THEN both resources are linked to the page

**SW-078** — As Alex (Security Engineer), I want a domain graph showing cross-domain connections so that I can identify connections to known-malicious domains.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a site linking to `cdn.example.com` and `analytics.com`, WHEN `get_domain_connections("example.com")` is called, THEN both external domains are returned

**SW-079** — As Sam (Forensics Investigator), I want GraphML export so that I can import site structure into external graph analysis tools (Gephi, Cytoscape).

- **Priority:** Could Have
- **Acceptance Criteria:**
  - GIVEN a crawled site, WHEN `export_graphml("site")` is called, THEN a valid GraphML document is returned

---

### EPIC 7: Plugin System

**SW-080** — As Taylor (Plugin Developer), I want a stable PluginBase interface with `initialize()`, `analyze()`, `metadata()`, and `version()` methods so that I can build plugins with a clear contract.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a Python file implementing PluginBase, WHEN the plugin system loads it, THEN `initialize()` is called once at startup and `analyze()` is called per page

**SW-081** — As Alex (Security Engineer), I want plugins isolated in subprocesses so that a malicious or buggy plugin cannot crash the main Sentinel Web process.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a plugin that calls `os._exit(1)`, WHEN the plugin runs, THEN only the subprocess dies; the main pipeline continues to the next analyzer

**SW-082** — As Taylor (Plugin Developer), I want automatic plugin discovery from configured directories so that installing a plugin is as simple as dropping a file in the right folder.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN `plugin_dirs: [./my-plugins]` and a valid plugin at `./my-plugins/custom_analyzer.py`, WHEN Sentinel Web starts, THEN the plugin is discovered, loaded, and listed in startup logs

**SW-083** — As Alex (Security Engineer), I want plugins constrained to read-only analysis (no DB writes, no network access) so that third-party plugins cannot exfiltrate data.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a plugin that attempts to write to the SQLite database, WHEN the plugin runs in its subprocess, THEN the write is prevented or the process lacks access

**SW-084** — As Taylor (Plugin Developer), I want plugins to declare their compatible Sentinel Web version so that version mismatches are caught at load time, not at runtime.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a plugin declaring compatibility with v0.1, WHEN loaded in v0.2 with breaking changes, THEN the plugin is skipped with a warning

---

### EPIC 8: CLI & Configuration

**SW-085** — As Priya (Solo Dev), I want a simple `sentinel crawl <url>` command so that I can start a crawl with one command.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN no arguments except a URL, WHEN `sentinel crawl https://example.com` runs, THEN the crawl starts with default configuration and produces report files

**SW-086** — As Carlos (Agency Manager), I want a `sentinel crawl-file <path>` command so that I can batch-crawl multiple sites from a URL list.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a file with 3 URLs (one per line), WHEN `sentinel crawl-file urls.txt` runs, THEN all 3 sites are crawled sequentially

**SW-087** — As Priya (Solo Dev), I want a `sentinel search <query>` command so that I can find specific content across my crawl history.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a crawled site containing "privacy policy", WHEN `sentinel search "privacy policy"` runs, THEN pages containing that phrase are returned with title and URL

**SW-088** — As Carlos (Agency Manager), I want a `sentinel report <session-id>` command so that I can regenerate reports from past crawls without re-crawling.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN session ID 5 exists in the database, WHEN `sentinel report 5` runs, THEN reports are regenerated from stored data

**SW-089** — As Carlos (Agency Manager), I want a `sentinel sessions` command so that I can view all past crawl sessions and their status.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN 3 past sessions in the database, WHEN `sentinel sessions` runs, THEN a list of sessions with ID, date, URL, and page count is displayed

**SW-090** — As Taylor (Plugin Developer), I want a `sentinel version` command so that I can verify which version I'm developing against.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN any installation, WHEN `sentinel version` runs, THEN a semantic version string is printed and exit code is 0

**SW-091** — As Priya (Solo Dev), I want YAML configuration file support so that I don't have to type all options on the command line every time.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN a valid `sentinel_web.yaml` config file, WHEN `sentinel crawl` runs with `--config`, THEN all specified values are applied

**SW-092** — As Jordan (SRE), I want CLI flags to override config file values so that I can temporarily change settings without editing files.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN config file sets `workers: 5`, WHEN `sentinel crawl --workers 10` runs, THEN 10 workers are used
  - GIVEN invalid YAML in config file, WHEN Sentinel Web starts, THEN it exits with code 2 and a descriptive error message

---

### EPIC 9: Testing & Quality

**SW-093** — As Riley (QA Engineer), I want a comprehensive unit test suite so that I can trust the tool's correctness.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN the test suite, WHEN `pytest` runs, THEN all tests pass on Linux, Windows, and macOS
  - Line coverage meets targets: Parser >= 95%, Analyzer >= 90%, Reporter >= 85%

**SW-094** — As Riley (QA Engineer), I want named test fixtures (valid.html, malformed.html, seo_spam.html, security_obfuscated.html, empty.html) so that parser and analyzer behavior is tested against known-good and known-bad inputs.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN `tests/fixtures/seo_spam.html`, WHEN the SEO analyzer runs, THEN keyword stuffing and hidden content findings are produced
  - GIVEN `tests/fixtures/security_obfuscated.html`, WHEN the Security analyzer runs, THEN obfuscation findings are produced

**SW-095** — As Jordan (SRE), I want cross-platform CI so that the tool is verified to work on Linux, Windows, and macOS before every release.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - GIVEN a PR, WHEN CI runs, THEN the test suite executes on Linux, Windows, and macOS agents
  - All three platforms must pass before merge

---

### EPIC 10: Documentation & DevOps

**SW-096** — As Priya (Solo Dev), I want installation via `pip install sentinel-web` so that I can set up the tool in one command.

- **Priority:** Must Have
- **Acceptance Criteria:**
  - GIVEN Python 3.11+ on any supported platform, WHEN `pip install sentinel-web` runs, THEN the `sentinel` command is available on PATH

**SW-097** — As Taylor (Plugin Developer), I want complete architecture documentation so that I can understand module interfaces before writing a plugin.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - Documentation covers: architecture overview, module interface contracts, PluginBase API, configuration schema, and contribution guide

**SW-098** — As Carlos (Agency Manager), I want user documentation covering all CLI commands with examples so that I can train my team.

- **Priority:** Should Have
- **Acceptance Criteria:**
  - Documentation includes: installation, quickstart, all CLI commands with options, configuration reference, and report interpretation guide

---

## 3. Non-Functional Requirements

### 3.1 Performance

| ID | Requirement | Target | Measurement |
|---|---|---|---|
| NFR-P01 | Crawl throughput | >= 5 pages/second sustained | Pages crawled / elapsed wall-clock time |
| NFR-P02 | 10K-page crawl time | <= 30 minutes | Wall-clock time for 10,000 pages from single origin domain |
| NFR-P03 | Memory ceiling | <= 500 MB RSS | Resident Set Size during 10,000-page crawl |
| NFR-P04 | Search query latency | <= 500 ms (P95) | Time from query submission to results returned on 10K-document index |
| NFR-P05 | Report generation time | <= 30 seconds | Wall-clock time for 10,000 pages + 1,000 findings report generation |
| NFR-P06 | Concurrent workers | 1–50 (configurable) | User-controlled via `--workers` flag or config file |
| NFR-P07 | Request timeout | 1–300 seconds (configurable, default 30s) | Per-HTTP-request deadline |
| NFR-P08 | Disk usage (10K pages) | <= 500 MB (excluding raw HTML storage) | Database + search index file sizes |

### 3.2 Scalability

| ID | Requirement | Target |
|---|---|---|
| NFR-S01 | Multi-site support | 100+ seed URLs in a single session without performance cliff |
| NFR-S02 | Database capacity | 1,000,000+ page records in SQLite without accuracy degradation |
| NFR-S03 | Analysis accuracy at scale | No increase in false positive/negative rate as dataset grows |
| NFR-S04 | Search performance at scale | <= 500ms P95 query latency at 1M documents |

**Out of scope for v1:** Distributed crawling, sharded storage, horizontal scaling.

### 3.3 Portability

| ID | Requirement |
|---|---|
| NFR-PT01 | Linux support: x86_64 (glibc), aarch64 |
| NFR-PT02 | Windows support: x86_64 |
| NFR-PT03 | macOS support: x86_64 (Intel), arm64 (Apple Silicon) |
| NFR-PT04 | No platform-specific system calls — all OS interaction through Python stdlib or cross-platform libraries |
| NFR-PT05 | Installation via `pip install sentinel-web` on all supported platforms |
| NFR-PT06 | Python 3.11+ required (for type hints, pattern matching, async support) |

### 3.4 Reliability

| ID | Requirement | Recovery Strategy |
|---|---|---|
| NFR-R01 | Survive unexpected termination | Persist URL queue to disk every N pages; `--resume` reloads queue |
| NFR-R02 | Previously persisted data never lost on crash | SQLite WAL mode + transactional commits |
| NFR-R03 | Handle malformed HTML without crashing | Lenient parser (lxml `recover` mode), partial Page objects stored on error |
| NFR-R04 | Graceful network error handling | Retry with exponential backoff; skip unrecoverable URLs; continue remaining queue |
| NFR-R05 | Configuration validated at startup | Invalid YAML → exit code 2 before any network activity begins |
| NFR-R06 | Recover from Whoosh index corruption | Periodic index commits; rebuild from SQLite data if corruption detected |

### 3.5 Security

| ID | Requirement | Implementation |
|---|---|---|
| NFR-SEC01 | Never execute JS, HTML, or CSS from crawled websites | Parsing only — no browser engine, no eval, no DOM execution |
| NFR-SEC02 | Anti-XSS in report templates | Jinja2 auto-escaping enabled; all finding text fields HTML-escaped |
| NFR-SEC03 | Plugin code signature validation (if signed) | Optional signature verification before loading |
| NFR-SEC04 | Plugin subprocess isolation | Plugins execute in `multiprocessing` subprocesses; serialized I/O only |
| NFR-SEC05 | Input validation for all external inputs | URLs (scheme validation), config values (range checks), file imports (path sanitization) |
| NFR-SEC06 | No data exfiltration risk | HTTP GET only; no POST/PUT/DELETE; no telemetry; no cloud services |
| NFR-SEC07 | SQL injection prevention | Parameterized queries (SQLite `?` placeholders) |
| NFR-SEC08 | Path traversal prevention | Config file path validation; reject `../` sequences outside workspace |

**Threat Model Summary:**

| Threat | Mitigation | Severity |
|---|---|---|
| Malicious seed URL (javascript: scheme) | URL scheme validation: http/https only | Medium |
| XSS via finding evidence text | HTML escaping in report templates | Medium |
| Plugin executes arbitrary code | Subprocess isolation with serialized I/O | High |
| Path traversal via config | Path validation and sanitization | High |
| SQL injection via imported data | Parameterized queries | Medium |
| DOM-based attack via saved HTML | Never re-display raw HTML without sanitization | Medium |
| Crawler used for DoS | Configurable concurrency limits, rate limiting, robots.txt compliance | Low |

### 3.6 Accessibility

| ID | Requirement |
|---|---|
| NFR-A11Y-01 | CLI output uses plain text only — no ANSI escape codes required for meaning; screen-reader compatible |
| NFR-A11Y-02 | HTML reports meet WCAG 2.1 Level AA: semantic HTML structure, sufficient color contrast (4.5:1 min), alt text for any images, keyboard-navigable |
| NFR-A11Y-03 | JSON reports serve as machine-readable accessible alternative |
| NFR-A11Y-04 | Markdown reports render correctly on GitHub and are readable as plain text |

### 3.7 Maintainability

| ID | Requirement |
|---|---|
| NFR-M01 | Module interface contracts defined as Python Protocol classes |
| NFR-M02 | 100% of public module APIs documented with docstrings |
| NFR-M03 | Storage backend abstracted behind `StorageBackend` Protocol — enables drop-in PostgreSQL/MySQL in v2 |
| NFR-M04 | Schema migrations versioned, sequential, and automatically applied on connect |
| NFR-M05 | Plugin interface (`PluginBase`) versioned and backward-compatible within major versions |

### 3.8 Testability

| ID | Requirement | Target |
|---|---|---|
| NFR-T01 | Unit test coverage — Parser | >= 95% line coverage |
| NFR-T02 | Unit test coverage — Analyzer modules | >= 90% line coverage |
| NFR-T03 | Unit test coverage — Reporter | >= 85% line coverage |
| NFR-T04 | Unit test coverage — Crawler | >= 80% line coverage |
| NFR-T05 | Unit test coverage — Indexer | >= 80% line coverage |
| NFR-T06 | Unit test coverage — Graph Engine | >= 70% line coverage |
| NFR-T07 | Unit test coverage — Plugin System | >= 70% line coverage |
| NFR-T08 | Integration tests | Pipeline stage pairs tested together (Crawler+Parser, Indexer+Analyzer) |
| NFR-T09 | Regression tests | Fixed test fixtures for known-good and known-malformed HTML |
| NFR-T10 | Performance tests | Throughput, memory, and latency benchmarks via pytest-benchmark |
| NFR-T11 | All tests pass on Linux, Windows, and macOS | CI gate for all PRs |

**Test Fixtures:**

| Fixture | Purpose |
|---|---|
| `tests/fixtures/valid.html` | Standard HTML5 document |
| `tests/fixtures/malformed.html` | Missing closing tags, nested errors, null bytes |
| `tests/fixtures/seo_spam.html` | Keyword stuffing, hidden content, spam anchors |
| `tests/fixtures/security_obfuscated.html` | Obfuscated JS, hidden iframes, base64 payloads |
| `tests/fixtures/empty.html` | Minimal empty HTML document |

### 3.9 Logging Standards

| ID | Requirement |
|---|---|
| NFR-L01 | Standard Python logging levels: DEBUG, INFO, WARNING, ERROR, CRITICAL |
| NFR-L02 | Log format: `YYYY-MM-DD HH:MM:SS,mmm [LEVEL] [module] message` |
| NFR-L03 | Sensitive data (cookies, tokens, passwords) never appear in log output |
| NFR-L04 | Log level configurable via `--log-level` flag and config file |
| NFR-L05 | INFO level: crawl start/stop, page count milestones (every 100 pages) |
| NFR-L06 | WARNING level: retries, robots.txt fetch failures, plugin warnings |
| NFR-L07 | ERROR level: storage failures, plugin crashes, unrecoverable HTTP errors |

### 3.10 Exit Codes

| Code | Meaning |
|---|---|
| 0 | Success — crawl completed, reports generated |
| 1 | General error — unspecified failure |
| 2 | Configuration error — invalid YAML, missing required field |
| 3 | Network error — seed URL unreachable, DNS failure |
| 4 | Storage error — disk full, database locked, permission denied |

### 3.11 Configuration Precedence

1. CLI flags (highest priority)
2. Configuration file (`sentinel_web.yaml`)
3. Built-in defaults (lowest priority)

---

## Appendix A: Requirements Traceability Matrix (Excerpt)

| Story ID | Epic | Persona | Source SRS ID | Priority |
|---|---|---|---|---|
| SW-001 | Crawler | Alex | CR-001 | Must Have |
| SW-002 | Crawler | Jordan | CR-003 | Must Have |
| SW-003 | Crawler | Carlos | CR-014 | Must Have |
| SW-004 | Crawler | Jordan | CR-009 | Must Have |
| SW-005 | Crawler | Riley | CR-002 | Must Have |
| SW-006 | Crawler | Priya | CR-008 | Must Have |
| SW-007 | Crawler | Alex | CR-004 | Must Have |
| SW-008 | Crawler | Maria | CR-005 | Must Have |
| SW-009 | Crawler | Priya | CR-006 | Must Have |
| SW-010 | Crawler | Jordan | CR-007 | Must Have |
| SW-011 | Crawler | Maria | CR-011 | Should Have |
| SW-012 | Crawler | Jordan | CR-012 | Should Have |
| SW-013 | Crawler | Jordan | CR-013 | Should Have |
| SW-014 | Crawler | Sam | CR-016 | Should Have |
| SW-015 | Crawler | Alex | CR-017 | Should Have |
| SW-016 | Crawler | Alex | CR-015 | Must Have |
| SW-017 | Crawler | Alex | CR-010 | Should Have |
| SW-018 | Parser | Maria | PR-001 | Must Have |
| SW-019 | Parser | Maria | PR-002 | Must Have |
| SW-020 | Parser | Priya | PR-003 | Must Have |
| SW-021 | Parser | Maria | PR-004 | Must Have |
| SW-022 | Parser | Alex | PR-005 | Must Have |
| SW-028 | Parser | Riley | PR-011 | Must Have |
| SW-030 | Parser | Alex | PR-014 | Must Have |
| SW-032 | Indexer | Alex | IX-001 | Must Have |
| SW-033 | Indexer | Priya | IX-002 | Must Have |
| SW-035 | Indexer | Jordan | IX-004 | Must Have |
| SW-040 | Analyzer-SEO | Maria | — | Must Have |
| SW-048 | Analyzer-Security | Alex | — | Must Have |
| SW-062 | Analyzer-Framework | Taylor | AN-006 | Must Have |
| SW-068 | Reporter | Carlos | RE-001 | Must Have |
| SW-080 | Plugin | Taylor | — | Should Have |
| SW-085 | CLI | Priya | — | Must Have |
| SW-091 | Config | Priya | — | Must Have |

*Full traceability matrix covering all 98 stories available in project tracking system.*

---

*End of SRS-Comprehensive.md*
