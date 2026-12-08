# Phase 0 — Tier-1 Source Probe Report

Probed live on **2026-12-08** (read-only HTTP GET requests, standard browser `User-Agent`, strict TLS verification enabled, no CAPTCHA/anti-bot bypass).

## Summary Matrix

| # | Source Key | Domain(s) Allowed | `robots.txt` | Primary Listing Endpoint | Date on Listing? | Pagination | Secondary / Cross-Check Source | Anti-Bot / Access Status |
|---|---|---|---|---|---|---|---|---|
| 1 | `employment_news` | `employmentnews.gov.in`, `www.employmentnews.gov.in`, `eneversion.nic.in` | TLS error on HTTPS | `https://employmentnews.gov.in/NewEmp/Home.aspx` | Yes (weekly issue) | Section links (`MoreContentNew.aspx`) | Paid e-paper PDFs via `pdf_watch` (`d:\Downloads\eneversion.nic.in_epaper_*.pdf`) | **BLOCKED (Expired TLS cert on HTTPS; port 80 times out)** — connector reports explicit error (`INCOMPLETE`) until cert is renewed; full e-paper handled via `pdf_watch` |
| 2 | `cu_chayan` | `curec.samarth.ac.in` | HTTP 404 (no restrictions) | `https://curec.samarth.ac.in/index.php/search/site/search` | Yes (relative: `Posted N days ago`) | Active portal cards (`div.card.border.p-3`, 23 active cards on probe) | `/index.php/search/site/universitylist` | **OK (HTTP 200)** — clean server-rendered Bootstrap HTML; apply URL `/index.php/form/site/apply?id=<data-id>` |
| 3 | `freejobalert` | `freejobalert.com`, `www.freejobalert.com` (strict) | HTTP 200 (`Allow: /`, disallows `/api/`, `/*?utm_`) | `https://www.freejobalert.com/latest-notifications/` | Yes (`DD/MM/YYYY` in `td.latcpb`) | Single multi-category table page (`tr.lattrbord`) | RSS `https://www.freejobalert.com/feed/` (100 items) + `https://www.freejobalert.com/google-news-sitemap.xml` | **OK (HTTP 200)** — Cloudflare fronted, no challenge triggered; direct `.gov.in`/`.ac.in` PDF links inside article pages |
| 4 | `sarkariresult` | `sarkariresult.com`, `www.sarkariresult.com` (strict) | HTTP 200 (`Allow: /`, lists `sitemap.xml` & `feed_rss.xml`) | WP REST API `https://www.sarkariresult.com/wp-json/wp/v2/posts` + `https://www.sarkariresult.com/latestjob/` | Yes in WP-JSON/RSS (`YYYY-MM-DD`); `latestjob/` shows `Last Date : DD/MM/YYYY` | WP-JSON `?per_page=100&page=N` | HTML `https://www.sarkariresult.com/latestjob/` (1,180+ links) + RSS `https://www.sarkariresult.com/feed/` | **OK (HTTP 200)** — Apache + WordPress; strict domain check rejects `.com.cm`/clone sites |
| 5 | `indgovtjobs` | `indgovtjobs.in`, `www.indgovtjobs.in` | HTTP 200 (`Allow: /`, disallows `/search`) | Blogger RSS `https://www.indgovtjobs.in/feeds/posts/default?alt=rss` | Yes (`pubDate` RFC-2822 & sitemap `<lastmod>`) | RSS `start-index` + `max-results`; Sitemap `?page=1..21` | `https://www.indgovtjobs.in/sitemap.xml?page=1`..`N` | **OK (HTTP 200)** — Google Blogger (`GSE`), no anti-bot wall |
| 6 | `facultytick` | `facultytick.com`, `www.facultytick.com` | HTTP 200 (`Allow: /`, disallows `/admin/`) | WP REST API `https://facultytick.com/wp-json/wp/v2/posts` | Yes (`date` ISO-8601 + URL `/YYYY/MM/DD/...`) | WP-JSON `?per_page=100&page=N` | RSS `https://facultytick.com/feed/` + Yoast `sitemap_index.xml` | **OK (HTTP 200)** — WordPress + Yoast SEO; full post HTML included in WP-JSON |
| 7 | `scifellow` | `scifellow.com`, `www.scifellow.com` | HTTP 200 (`Allow: /`, disallows `/wp-admin/`) | WP REST API `https://scifellow.com/wp-json/wp/v2/sf_position` | Yes (`date` ISO-8601 + sitemap `<lastmod>`) | WP-JSON `?per_page=100&page=N` + HTML `/positions/?sf_pg=N` | `https://scifellow.com/sf_position-sitemap.xml` + `https://scifellow.com/sitemap.rss` | **OK (HTTP 200)** — WordPress custom post type `sf_position` + AIOSEO; direct official `.pdf` links on detail pages |

---

## Detailed Site Findings

### 1. Employment News (`employmentnews.gov.in`) + E-Paper PDFs (`eneversion.nic.in`)
- **Live HTTP/HTTPS Probe**:
  - `https://employmentnews.gov.in/` and `/NewEmp/Home.aspx` failed strict TLS verification with `[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired`.
  - Plain HTTP (`http://employmentnews.gov.in/NewEmp/Home.aspx`) timed out (port 80 filtered/unreachable).
  - **Honest handling**: The `employment_news` web connector does **not** bypass TLS verification or silently return an empty success. When strict HTTPS fails, it records the explicit TLS/connection error in `ConnectorEnumerationResult.errors` with `boundary_proof.reached = False` and `page_gaps = [1]` so the auditor marks the web source `INCOMPLETE` loudly.
- **Local E-Paper PDF Inspection (`d:\Downloads`)**:
  - Found two real Employment News e-paper PDFs:
    - `eneversion.nic.in_epaper_edition_1239_Issue+no+34+%2C+21+-+27+November+2026_page_40.pdf` (76 pages, `Skia/PDF` Chrome print export, edition **21–27 November 2026**).
    - `eneversion.nic.in_epaper_edition_1243_Issue+no+36+%2C+05+-+11+December+2026_page_28.pdf` (49 pages, `Skia/PDF` Chrome print export, edition **05–11 December 2026**).
  - **Critical discovery**: Both PDFs are **100% rasterized image-only PDFs** (`0` embedded text characters across all pages, 1 full-page raster image per page).
  - **Connector design (`pdf_watch.py`)**:
    - Filters strictly by pattern (`eneversion.nic.in_epaper_*.pdf` by default) so unrelated personal PDFs in `d:\Downloads` are never touched.
    - Parses edition date range directly from the filename (`21 - 27 November 2026`, `05 - 11 December 2026`) and overlaps against `[date_from, date_to]`.
    - For text-layer PDFs (or PDFs with an OCR sidecar `.txt`), splits advertisements on `Advt. No.` / `Advertisement No.` / `Employment Notice` / `EN \d+/\d+` / institution headers and extracts printed official URLs (e.g. `https://www.manit.ac.in`).
    - For 0-text image-only PDFs, emits an explicit `Sighting` referencing the local PDF URI with `SCANNED_PDF_REQUIRES_OCR` metadata so the pipeline's `extractor.py` runs Gemini Vision OCR (when API key is set) or marks it `FAILED: Scanned PDF requires OCR` — never silently dropped.

### 2. CU-Chayan (`curec.samarth.ac.in`)
- **Robots & Sitemap**: `/robots.txt` and `/sitemap.xml` return HTTP 404.
- **Listing Structure**: `https://curec.samarth.ac.in/` redirects to `/index.php/search/site/index`; active vacancies live at `https://curec.samarth.ac.in/index.php/search/site/search` (HTTP 200, ~261 KB).
- **Selectors**:
  - Card container: `div.card.border.p-3[data-id]` (23 cards on probe).
  - Organisation: `h5.fw-bold` (e.g., `National Sanskrit University`).
  - Post & metadata: `<small>` tags containing post title (`Assistant Professor`), employment type (`Permanent`), state, `Department: ...`, `Advertisement No:- ...`, `Vacancy: N`, and relative date `Posted N days ago`.
  - Apply/Detail link: constructed from button `.apply_to_this_job_button[data-id]` → `https://curec.samarth.ac.in/index.php/form/site/apply?id=<hash>`.
- **Official Domain**: `curec.samarth.ac.in` is itself an official UGC/Samarth `.ac.in` domain.

### 3. FreeJobAlert (`www.freejobalert.com`)
- **Robots & Sitemaps**: `/robots.txt` explicitly `Allow: /` (disallows `/api/`, `/*?utm_`, `/*?amp`). Declares `sitemap.xml`, `sitemap-general.xml`, and `google-news-sitemap.xml`.
- **Listing Structure**:
  - `https://www.freejobalert.com/latest-notifications/` contains 10 category tables with rows `tr.lattrbord`:
    - `td.latcpb`: Post Date (`DD/MM/YYYY`, e.g., `08/12/2026`)
    - `td.latcr`: Recruitment Board (e.g., `BOB`, `IPPB`, `RBI`)
    - `td.latceb`: Exam / Post Name
    - `td.latcqb`: Qualification
    - `td.latcab`: Advt No
    - `td.latclb`: Last Date (`DD-MM-YYYY`)
    - `td.latcmb a[href]`: Detail article URL (`/articles/...`)
- **Cross-Check Sources**:
  - RSS: `https://www.freejobalert.com/feed/` (100 items, RFC-2822 `<pubDate>`, `<title>`, `<link>`, `<description>`).
  - News Sitemap: `https://www.freejobalert.com/google-news-sitemap.xml` (recent articles with `<news:publication_date>`).
- **Detail Page Official Links**: Clean direct links to official PDFs and websites (e.g., `https://www.uktech.ac.in/downloadmedia/.../Advertisement_07122026.pdf`). Internal tool links on `slate.freejobalert.com` are explicitly excluded.

### 4. SarkariResult (`www.sarkariresult.com`)
- **Domain Safety**: Strictly allows ONLY `sarkariresult.com` and `www.sarkariresult.com`; clone domains (`.com.cm`, `.org`, `.info`, etc.) are rejected at URL validation time.
- **Robots & Feeds**: `/robots.txt` allows `/` and declares `feed_rss.xml` (redirects to `/feed/`). WordPress 7.x + Rank Math.
- **Primary Chronological Source**: `https://www.sarkariresult.com/wp-json/wp/v2/posts?per_page=100&page=N` returns HTTP 200 JSON with exact `date`, `modified`, `link`, and `title.rendered`, enabling strict newest-to-oldest pagination and exact date-boundary proof.
- **Cross-Check Sources**:
  - `https://www.sarkariresult.com/latestjob/` (1,180+ `<li><a href="https://www.sarkariresult.com/2026/...">Title | Last Date : DD/MM/YYYY</a></li>` active links).
  - `https://www.sarkariresult.com/feed/` (RSS 2.0).
- **Detail Page Official Links**: Direct official PDFs and websites (e.g., `https://bpsc.bihar.gov.in/wp-content/uploads/.../Advertisement-272026-...pdf`).

### 5. IndGovtJobs (`www.indgovtjobs.in`)
- **Platform**: Google Blogger (`GSE`).
- **Robots**: `Allow: /`, `Disallow: /search`, `Disallow: /share-widget`, `Sitemap: https://www.indgovtjobs.in/sitemap.xml` (21 paginated sub-sitemaps `?page=1..21`).
- **Primary Chronological Source**:
  - Blogger RSS feed `https://www.indgovtjobs.in/feeds/posts/default?alt=rss&max-results=100&start-index=N` with exact `<pubDate>`, `<title>`, `<link>`, and HTML `<description>` (containing official links!).
- **Cross-Check Source**:
  - `https://www.indgovtjobs.in/sitemap.xml?page=1` (sorted newest-to-oldest by `<lastmod>`, covering several months on page 1 alone).

### 6. FacultyTick (`facultytick.com`)
- **Platform**: WordPress + Yoast SEO, fronted by Cloudflare (no challenge on normal HTTP GET; note `www.facultytick.com` redirects to `https://facultytick.com/`).
- **Robots**: `Allow: /`, `Disallow: /admin/`, `Sitemap: https://facultytick.com/sitemap_index.xml`.
- **Primary Chronological Source**: `https://facultytick.com/wp-json/wp/v2/posts?per_page=100&page=N` (HTTP 200 JSON with exact `date`, `link`, `title.rendered`, and full `content.rendered` HTML).
- **Cross-Check Source**: `https://facultytick.com/feed/` (RSS 2.0, 20 items). URLs also embed exact publish dates (`/YYYY/MM/DD/slug/`).

### 7. SciFellow (`scifellow.com`)
- **Platform**: WordPress + All in One SEO (`sf_position` custom post type).
- **Robots**: `Allow: /`, `Disallow: /wp-admin/`, `Sitemap: https://scifellow.com/sitemap.xml`, `Sitemap: https://scifellow.com/sitemap.rss`.
- **Primary Chronological Source**: `https://scifellow.com/wp-json/wp/v2/sf_position?per_page=100&page=N` (HTTP 200 JSON with `date`, `link`, `title.rendered`, `content.rendered`).
- **Cross-Check Sources**:
  - `https://scifellow.com/sf_position-sitemap.xml` (and `sf_position-sitemap2.xml`), sorted newest-to-oldest with `<lastmod>`.
  - `https://scifellow.com/sitemap.rss` (RSS 2.0).
  - HTML archive: `https://scifellow.com/positions/` with `?sf_pg=2..48` pagination.
- **Detail Page Official Links**: Clean direct links to official institute PDFs (e.g., `https://www.iiti.ac.in/uploads/career/2026/Nov/...pdf` labeled `Read official notification`). Note `?sf_apply=<id>` is an internal redirector; direct external official links are preferred.
