# Job Radar: Architecture

This document describes how Job Radar is built: its components, data model, scan pipeline, and the rules that make its completeness proof trustworthy. For *what* it does and *why*, see [PRD.md](PRD.md); for UI design, see [DESIGN.md](DESIGN.md).

---

## 1. System overview

Job Radar is a single-user, local-first web application: one Python process plus a browser.

```mermaid
flowchart LR
    subgraph Browser
        SPA[React SPA<br/>Vite build in frontend/dist]
    end
    subgraph "Python process (uvicorn :8000)"
        API[FastAPI routers<br/>/api/*]
        SCHED[APScheduler<br/>auto-scan]
        PIPE[PipelineRunner]
        CONN[Connectors]
        ELIG[Eligibility engine]
        AI[AI provider<br/>Gemini or fallback]
    end
    DB[(SQLite<br/>data/job_radar.db)]
    ART[(Artifact store<br/>data/artifacts/sha256.ext)]
    WATCH[[PDF watch folder<br/>d:\Downloads]]
    WEB[(Source websites &<br/>official .gov.in/.ac.in/... sites)]
    GEM[(Gemini API<br/>optional)]

    SPA -- fetch /api --> API
    API --> PIPE
    SCHED --> PIPE
    PIPE --> CONN --> WEB
    CONN --> WATCH
    PIPE --> WEB
    PIPE --> ELIG
    PIPE --> AI --> GEM
    PIPE --> DB
    PIPE --> ART
    API --> DB
    API --> ART
```

| Layer | Technology |
|---|---|
| Web UI | React 19, TypeScript, react-router-dom 7, Tailwind CSS 3, lucide-react icons, Vite 6 |
| API | FastAPI, Pydantic v2, uvicorn |
| Persistence | SQLAlchemy 2.0 ORM on SQLite (WAL mode, foreign keys on) |
| Crawling | httpx (sync), BeautifulSoup4 + lxml, stdlib `RobotFileParser` |
| Documents | PyMuPDF (`fitz`) for PDF text, links and page rasterising; python-docx for CVs |
| AI (optional) | `google-genai` SDK, default model `gemini-2.5-flash` |
| Scheduling | APScheduler 3 `BackgroundScheduler` + `CronTrigger` |
| Tests | pytest + FastAPI `TestClient` |

**Deployment model.** `uvicorn app.main:app` on `127.0.0.1:8000`. In production mode FastAPI serves the built SPA from `frontend/dist` (with SPA route fallback); in development, Vite on `:5173` proxies `/api` to `:8000`. There is no auth, no external database, and no message queue.

---

## 2. Backend module map (`backend/app/`)

| Module | Responsibility |
|---|---|
| `main.py` | App factory, lifespan (create data dirs → `init_db(seed=True)` → start scheduler), CORS, `/api/health`, `/api/artifacts/{sha256}`, router mounting, SPA static serving |
| `config.py` | Paths (`DATA_DIR`, `DB_PATH`, `ARTIFACTS_DIR`, `FRONTEND_DIST_DIR`), env overrides, `OFFICIAL_DOMAIN_SUFFIXES`, HTTP timeout (25 s) and rate-limit delay (0.5 s) |
| `schemas.py` | Shared Pydantic models & enums: `AdState`, `MatchMode`, `Verdict`, `RunStatus`, `TrackerStatus`, `Sighting`, `BoundaryProof`, `ConnectorEnumerationResult`, `ExtractedPost`, `ProfileWhoIAm`, `ProfileWhatIWant`, `CriterionCheck`, `EvaluationResult`, `RoleOverview` |
| `db/` | `database.py` (engine, `SessionLocal`, `get_db`, `init_db`), `models.py` (ORM), `seed.py` (idempotent defaults) |
| `api/` | REST routers: `jobs`, `runs`, `profiles`, `sources`, `tracker`, `settings` |
| `connectors/` | `base.py` (`BaseConnector`), `registry.py`, `urls.py` (allow-list, official-domain check), `parsing.py` (HTML/RSS/sitemap/anti-bot); 7 Tier-1 site connectors; `pdf_watch`; `generic_config` |
| `pipeline/` | `fetcher`, `official_resolver`, `extractor`, `dedupe`, `auditor`, `runner` |
| `eligibility/` | `rules.py` (`RuleDefinition`, default rule lists, declarative builder), `criteria.py` (eligibility evaluators), `preferences.py` (preference evaluators), `taxonomy.py` (degree/subject/exam/city tables), `evidence.py`, `engine.py` (3-mode resolution + verdict) |
| `ai/` | `provider.py` (Gemini/fallback switch), `post_extractor.py` (Gemini path + dispatcher), `deterministic_post_extractor.py` (regex fallback), `cv_parser.py`, `summariser.py` |
| `utils/` | `dates.py`: shared date parsing (`parse_date_flexible`, `normalize_date_str`) |
| `storage/files.py` | Content-addressed artifact store with path-traversal-safe SHA-256 validation |
| `scheduler.py` | `ScanScheduler` singleton; reads schedule settings from DB; `run_scheduled_scan()` |

Dependency direction: `api` → `pipeline` → (`connectors`, `eligibility`, `ai`, `storage`) → `db`/`schemas`/`config`. `schemas.py` and `config.py` import nothing from the app.

---

## 3. Data model

All tables are created by `Base.metadata.create_all` (no migration tool). Rich nested values are stored as JSON text columns (`*_json`) with typed getters/setters on the model.

```mermaid
erDiagram
    PROFILE ||--o{ RUN : "evaluates for"
    PROFILE ||--o{ EVALUATION : has
    SOURCE ||--o{ SOURCE_RUN : "audited in"
    SOURCE ||--o{ AD_SIGHTING : "seen on"
    RUN ||--o{ SOURCE_RUN : contains
    RUN ||--o{ ADVERTISEMENT : "first processed in"
    SOURCE_RUN ||--o{ AD_SIGHTING : records
    ADVERTISEMENT ||--o{ AD_SIGHTING : "sighted as"
    ADVERTISEMENT ||--o{ POST : contains
    POST ||--o{ EVALUATION : "judged by"
    POST ||--o| AI_SUMMARY : "explained by"
    POST ||--o{ TRACKER : "tracked by"
```

| Table | Key columns | Notes |
|---|---|---|
| `profiles` | `name`, `mode`, `who_i_am_json`, `what_i_want_json`, `cv_who_i_am_json`, `cv_raw_text`, `cv_sha256`, `is_default` | `who_i_am_json` = manual/effective facts; `cv_who_i_am_json` = values parsed from CV (kept separately so CV-only mode ignores edits) |
| `sources` | `key` (unique), `source_type` (`plugin` / `pdf_watch` / `generic_config`), `category`, `base_url`, `allowed_domains_json`, `config_json`, `enabled`, `is_builtin`, `baseline_count`, `last_status`, `health_alert` | `baseline_count` is an EWMA (0.7 old / 0.3 new) of discovered listings, used for drop-to-zero alerts |
| `runs` | `date_from`, `date_to`, `status`, `trigger` (`manual` / `scheduled` / `pdf_upload`), `source_ids_json`, counters, `coverage_percent`, `error_summary` | Counters are written by the auditor, never incremented ad hoc |
| `source_runs` | `run_id`, `source_id`, `status`, `pages_walked`, `boundary_proof_json`, `page_gaps_json`, `discovered/evaluated/failed/deduped_count`, `relist_diff_count`, `errors_json`, `health_alert` | One per (run, source) |
| `advertisements` | `state`, `state_history_json`, `primary_listing_url`, `official_page_url`, `official_pdf_url`, `apply_url`, `doc_sha256`, `organization`, `advt_no`, `dedupe_key`, `extracted_text`, `ocr_used`, `failure_reason`, `retry_count` | The canonical official ad; survives across runs |
| `ad_sightings` | `advertisement_id`, `source_id`, `source_run_id`, `run_id`, `listing_url`, `listed_date`, `page_number`, `raw_snippet`, `direct_official_url` | Every place an ad was seen; attached idempotently |
| `posts` | Extracted facts (`vacancies_*`, `pay_level`, `start_date`, `last_date`, `age_limit`, `fee`, `location`, …) + structured eligibility (`required_degrees_json`, `required_subjects_json`, `min_marks_percent`, `required_exams_json`, `phd_required`, `phd_exempted_by_net`, `min_experience_years`, `max_age_years`) + `evidence_quotes_json` | One advertisement → N posts. Dates are stored as strings (official text may be relative) |
| `evaluations` | `post_id`, `profile_id`, `mode`, `verdict`, `summary`, `checklist_json` | Cache keyed by (post, profile, mode); deleted for a profile when its CV is re-uploaded |
| `ai_summaries` | `post_id` (unique), `summary`, `day_to_day_json`, `career_path`, `is_ai_generated` | One per post |
| `tracker` | `post_id`, `status` (`none`/`saved`/`applied`/`dismissed`), `notes`, `applied_at` | Latest row per post wins |
| `settings` | `key` (PK), `value_json` | Key–value app settings (see §8) |

Binary documents are **not** stored in SQLite. They go to `data/artifacts/<sha256>.<ext>` and are referenced by `advertisements.doc_sha256` / `profiles.cv_sha256`. Uploaded PDFs are also kept under `data/uploads/run_<id>/`.

---

## 4. The scan pipeline

### 4.1 Run orchestration

```mermaid
sequenceDiagram
    participant UI as UI / Scheduler
    participant API as POST /api/runs
    participant R as PipelineRunner
    participant C as Connector
    participant A as CompletenessAuditor
    UI->>API: date_from, date_to, source_ids
    API->>API: create Run(PENDING)
    API-->>UI: run (background task started)
    API->>R: execute_run(run_id)
    loop each selected Source
        R->>R: create SourceRun(RUNNING)
        R->>C: enumerate(date_from, date_to, max_pages)
        C-->>R: sightings + BoundaryProof + errors
        loop each Sighting
            R->>R: process_sighting() → state machine
        end
        opt crawl clean & boundary reached
            R->>C: enumerate() again (re-list verification)
            R->>R: process new sightings only
        end
        R->>A: audit_source_run()
    end
    R->>A: audit_run() → COMPLETE / INCOMPLETE
```

- `POST /api/runs` runs the pipeline in a FastAPI `BackgroundTasks` thread with its own session (or synchronously when `sync=true`, used by tests). The UI polls `GET /api/runs/{id}` every 2 s.
- `POST /api/runs/upload-pdf` runs **synchronously**: the PDF is saved to `data/uploads/run_<id>/`, split into sightings by the `pdf_watch` connector (or treated as one sighting), and processed.
- `POST /api/runs/{id}/retry-failed` re-processes every `FAILED` ad linked to the run (via sightings or `run_id`) with `force_retry=True`, then re-audits.
- The scheduler creates a `trigger="scheduled"` run covering `today − lookback_days … today` over all enabled sources.
- Max pages per source = `max(100, source.config.max_pages)` unless overridden.

### 4.2 Per-advertisement state machine

Implemented in `PipelineRunner.process_sighting` / `_advance_ad_from_discovered`. Each transition is appended to `state_history_json` via `Advertisement.record_transition()` with timestamp, note and evidence (URLs, HTTP status, bytes, hop count, SHA-256, page/char counts).

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> LISTING_PAGE_READ: listing fetched OK, no anti-bot wall
    LISTING_PAGE_READ --> OFFICIAL_LINK_FOUND: resolver found official page/PDF
    OFFICIAL_LINK_FOUND --> OFFICIAL_DOC_DOWNLOADED: official doc fetched
    OFFICIAL_DOC_DOWNLOADED --> TEXT_EXTRACTED: text layer or OCR ≥ threshold
    TEXT_EXTRACTED --> POSTS_EXTRACTED: ≥1 post extracted
    POSTS_EXTRACTED --> EVALUATED: verdict per post for active profile
    DISCOVERED --> FAILED
    LISTING_PAGE_READ --> FAILED
    OFFICIAL_LINK_FOUND --> FAILED
    OFFICIAL_DOC_DOWNLOADED --> FAILED
    TEXT_EXTRACTED --> FAILED
    FAILED --> DISCOVERED: retry (next run or retry-failed)
    EVALUATED --> [*]
```

Rules:

1. **Every exception is caught** and becomes `FAILED: Unexpected pipeline exception (...)`. An ad never disappears.
2. **Never `NOT_ELIGIBLE` on infrastructure errors.** Crawl/link/extraction problems are `FAILED`; verdicts come only from the eligibility engine.
3. **Idempotent re-sighting.** If the listing URL already maps to an `EVALUATED` ad, the sighting is attached and evaluations are refreshed for the current profile; no re-download. `FAILED`/interrupted ads are retried (`retry_count++`).
4. **De-duplication** (see §4.5) can short-circuit at `OFFICIAL_DOC_DOWNLOADED` (same SHA-256) or `POSTS_EXTRACTED` (same org + advt no). The duplicate's sightings are merged into the canonical ad.
5. On retry, stale `Post` rows of the ad are deleted before fresh posts are inserted.

### 4.3 Connectors

All connectors subclass `BaseConnector` (`connectors/base.py`) and register via `@register_connector("<key>")`. Contract:

```python
def enumerate(self, date_from: date, date_to: date, max_pages: int = 25) -> ConnectorEnumerationResult
    # sightings, pages_walked, boundary_proof (reached, stop_reason, last_page,
    # oldest/newest item date, cross_checked_source, page_gaps), errors
def extract_candidate_official_links(self, listing_html: str, listing_url: str) -> list[str]  # optional override
```

`BaseConnector` provides: exact-host allow-listing (`DomainNotAllowedError` on anything else, which blocks clone domains like `sarkariresult.com.cm`), robots.txt checks (cached per origin), per-request throttle (0.5 s default), a shared `httpx.Client`, RSS/sitemap parsers, flexible date parsing, anti-bot detection, and a reusable `_enumerate_wp_json()` walker for WordPress REST APIs with RSS cross-check.

| Key | Site | Strategy |
|---|---|---|
| `employment_news` | employmentnews.gov.in | HTML home + "In Focus" pages; strict TLS (currently fails → explicit error, `INCOMPLETE`) |
| `cu_chayan` | curec.samarth.ac.in | Bootstrap cards `div.card.border.p-3[data-id]`, relative "Posted N days ago" dates |
| `freejobalert` | freejobalert.com | `latest-notifications/` tables `tr.lattrbord`; RSS cross-check |
| `sarkariresult` | sarkariresult.com | WP REST `/wp-json/wp/v2/posts` + `latestjob/` HTML |
| `indgovtjobs` | indgovtjobs.in | Blogger RSS with `start-index` paging; sitemap cross-check |
| `facultytick` | facultytick.com | WP REST posts + RSS |
| `scifellow` | scifellow.com | WP REST custom type `sf_position`; prefers direct official PDF links |
| `pdf_watch` | local folder | Matches `eneversion.nic.in_epaper_*.pdf`; parses edition dates from filename; splits text-layer PDFs on `Advt. No.` / institution headers; image-only PDFs → one sighting tagged `SCANNED_PDF_REQUIRES_OCR`; honours `<name>.ocr.txt`/`.txt` sidecars |
| `generic_config` | user-added | CSS selectors (`item_selector`, `title_selector`, `link_selector`, `date_selector`, `date_format`), pagination by `next_page_selector` or `page_url_template` (`{page}`), or `rss_url` |

Probe findings for each Tier-1 site are documented in [docs/source_probe.md](source_probe.md).

### 4.4 Official link resolution (`pipeline/official_resolver.py`)

1. **Local PDF** (pdf_watch / upload / employment_news) → the file itself is the official document (or a printed official PDF URL is fetched if reachable).
2. **Listing URL is itself an official PDF** → accept directly.
3. **Otherwise** gather candidates from the listing HTML (anchors, connector-specific candidates, the sighting's `direct_official_url`, plain-text URLs), score them (notification/advertisement keywords and `.pdf` up; admit card/syllabus/tender etc. down), and try them in order. An official HTML page may be followed **one hop** deeper to its advertisement PDF. An apply link is captured separately.

"Official" = host ends with one of `OFFICIAL_DOMAIN_SUFFIXES` (`.gov.in .nic.in .ac.in .res.in .edu.in .org.in .ernet.in`), or is in `VERIFIED_INSTITUTION_DOMAINS` (PSUs, banks, exam portals…), or in the `verified_official_domains` setting, and is **not** in `BLOCKED_NON_OFFICIAL_DOMAINS` (aggregators, social media, URL shorteners, ad networks).

### 4.5 Extraction, AI and de-duplication

- **Fetcher** (`pipeline/fetcher.py`): HTTP(S) or local `file://`/disk paths; 2 retries with linear backoff; does not retry deterministic 4xx (except 429); returns a `FetchResponse` (never raises).
- **DocumentExtractor**: saves bytes to the artifact store first (SHA-256), then:
  - PDF → PyMuPDF text + embedded links. If average < **100 chars/page** → scanned: use sidecar OCR text if provided, else Gemini Vision OCR (pages rasterised at 180 dpi, max 25 pages), else `FAILED: Scanned PDF requires OCR / Gemini API key`.
  - HTML/text → visible text + links.
  - E-paper segments use the segment's own text instead of the whole PDF.
- **Post extraction** (`ai/post_extractor.py`, fallback in `ai/deterministic_post_extractor.py`): Gemini structured JSON (`temperature 0`, first 45 000 chars, quotes forced to be verbatim) with post-processing that re-anchors quotes to the source text; deterministic regex parser as fallback (splits multi-post ads, extracts dates, vacancies, pay level, age, degrees/subjects, marks, exams, Ph.D./NET exemption, essential experience).
- **Role overview** (`ai/summariser.py`): Gemini JSON, or archetype-based deterministic text. Always flagged `is_ai_generated=True`.
- **CV parsing** (`ai/cv_parser.py`): PDF/DOCX/TXT → text → Gemini or regex → `ProfileWhoIAm`.
- **De-duplication** (`pipeline/dedupe.py`): (a) same `doc_sha256` as an already-`EVALUATED` ad; (b) same normalised `(organization, advt_no)` (stop-word-stripped org tokens, prefix-stripped advt no) as an ad at `POSTS_EXTRACTED`/`EVALUATED`. E-paper segments from one PDF share a SHA-256, so they are keyed `epaper_seg:<listing_url>` and skip SHA dedupe.

AI is always optional: `AIProvider.is_configured` is false without a key or SDK, and every Gemini call returns `None` on error so callers fall back deterministically.

### 4.6 Completeness audit (`pipeline/auditor.py`)

Per `SourceRun`:

```
discovered = distinct ads sighted in this source run
coverage%  = 100 × evaluated / discovered          (100 if discovered = 0 and boundary cleanly proven, else 0)
COMPLETE  ⇔ boundary.reached ∧ page_gaps = ∅ ∧ errors = ∅
            ∧ failed = 0 ∧ unprocessed = 0 ∧ discovered = evaluated + failed
```

Per `Run`: union of ads sighted in the run or attached via `run_id`; `COMPLETE` ⇔ every SourceRun is `COMPLETE` and the same ad-accounting holds. Also computes `eligible_count`/`needs_check_count` for the run's profile and a human `error_summary`.

Health: if a source discovers 0 listings while its baseline > 0 (or a crawl error occurs) a `health_alert` is set on both `Source` and `SourceRun`.

---

## 5. Eligibility engine

```mermaid
flowchart LR
    CV[cv_who_i_am] --> RES
    MAN[who_i_am / manual overrides] --> RES
    PREF[what_i_want] --> RES
    MODE{mode} --> RES[resolve_effective_profile]
    RES --> RULES[8 eligibility rules]
    RES --> PRULES[4 preference rules<br/>manual_only & hybrid only]
    RULES --> CL[checklist of CriterionCheck]
    PRULES --> CL
    CL --> V{any fail? → NOT_ELIGIBLE<br/>any check? → NEEDS_CHECK<br/>else ELIGIBLE}
```

| Mode | Effective "who I am" | Preferences applied |
|---|---|---|
| `cv_only` | CV-parsed values only | No |
| `manual_only` | Manual values only; unspecified fields default to *unknown* (no invented NET/GATE/65%) | Yes |
| `hybrid` | CV values overlaid with non-null manual overrides | Yes |

Eligibility rules (`DEFAULT_ELIGIBILITY_RULES`): degree & subject (with degree ranking, aliases, subject synonym families, "relevant subject" → check), minimum marks, qualifying exam (NET/GATE/SET/CSIR…), Ph.D. requirement (with NET exemption), essential experience, age limit (GoI relaxations: OBC +3, SC/ST +5, PwBD +10), category vacancy available, application deadline open. Preference rules: job type, state/location (city → state map), minimum 7th-CPC pay level, keywords.

Each rule returns a `CriterionCheck(status ∈ {pass, fail, check}, requirement, candidate_value, evidence_quote)`. Rules are data-driven `RuleDefinition`s; `EligibilityEngine.register_rule()` and `build_declarative_rule()` allow extension without touching the engine.

Evaluations are cached per (post, profile, mode). The jobs API evaluates **dynamically** (not cached) when request-level filter overrides are supplied (`GET /api/jobs?...` with filter params or `POST /api/jobs/evaluate-preview`).

---

## 6. REST API

All under `/api`. Interactive docs at `/docs`.

| Method & path | Purpose |
|---|---|
| `GET /health` | `{status, ai_configured}` |
| `GET /artifacts/{sha256}` | Stream a stored document inline |
| `GET /jobs` | List posts with verdicts; `tab` (`eligible`/`needs_check`/`all`/`saved`), `profile_id`, `mode`, `q`, `source_id`, `date_from`/`date_to`/`date_field` (`listed`/`last_date`), `limit`/`offset`, optional filter overrides; returns `items`, `counts` (incl. `failed_ads`), `has_more` |
| `POST /jobs/evaluate-preview` | Same list, evaluated against ad-hoc `who_i_am`/`what_i_want` without saving |
| `GET /jobs/{post_id}` | Full detail: facts, checklist, AI overview, official/local/apply links, sightings, state history, tracker |
| `GET/POST /profiles`, `GET/PUT/DELETE /profiles/{id}` | Profile CRUD |
| `POST /profiles/upload-cv` | Multipart CV → parsed `who_i_am`; clears the profile's cached evaluations |
| `GET/POST /sources`, `PATCH/PUT/DELETE /sources/{id}` | Source CRUD / enable toggle |
| `POST /sources/test` | Live preview of a generic CSS-selector config |
| `GET/POST /runs`, `GET /runs/{id}` | List / start / detail (source runs + ad ledger) |
| `POST /runs/upload-pdf` | Multipart PDF → synchronous run |
| `POST /runs/{id}/retry-failed` | Retry all failed ads of a run |
| `GET /tracker`, `GET/PUT /tracker/{post_id}` | Save / applied / dismissed / notes |
| `GET/PUT /settings` | App settings (API key returned masked); PUT reconfigures the scheduler |

---

## 7. Frontend architecture (`frontend/src/`)

| Path | Role |
|---|---|
| `main.tsx`, `App.tsx` | Router: `/` Jobs, `/jobs/:id`, `/scan`, `/coverage`, `/profile`, `/websites`, `/settings`; unknown → `/` |
| `context/AppContext.tsx` | Global state: health, profiles, active profile id & match mode (persisted in `localStorage` keys `job_radar_profile_id`, `job_radar_match_mode`), offline flag |
| `api/client.ts` | Typed `fetch` wrapper over `/api` (`request<T>`, query builder) |
| `types/api.ts` | TypeScript mirrors of backend payloads |
| `pages/` | One component per route |
| `components/` | `Layout`, `JobCard`, `VerdictBadge`/`RunStatusBadge`/`AdStateBadge`, `MatchChecklist`, `KeyFactsGrid`, `FilterDrawer`, `CoverageTable`, `StateAuditTrail`, `AddWebsiteModal`, `EmptyState` |
| `utils/format.ts` | `en-IN` date formatting and deadline urgency tones |

No state-management library and no data-fetching library: pages call `api.*` in `useEffect`/`useCallback`, and RunScan polls while a run is active.

---

## 8. Configuration & settings

Precedence for the Gemini key: explicit argument → DB setting `gemini_api_key` → `GEMINI_API_KEY`/`GOOGLE_API_KEY` env → `settings.gemini_api_key`.

Settings keys (table `settings`): `gemini_api_key`, `gemini_model`, `ai_provider`, `pdf_watch_folder` (also syncs the `pdf_watch` source config), `schedule_enabled`, `schedule_frequency`, `schedule_time`, `auto_scan_schedule` (`off`/`daily`/`weekly`, kept in sync with the previous two), `auto_scan_time`, `auto_scan_day`, `auto_scan_lookback_days`, `active_profile_id`, `verified_official_domains`.

The seeder (`db/seed.py`) is idempotent and runs at every startup: it only inserts missing profile/sources/settings and never overwrites user changes.

---

## 9. Cross-cutting concerns

| Concern | Approach |
|---|---|
| **Safety / ethics of crawling** | Exact domain allow-lists, robots.txt honoured, 0.5 s throttle, identifiable UA on the document fetcher, anti-bot walls detected and reported, never bypassed; strict TLS (no `verify=False`). |
| **Security** | Local-only bind; artifact endpoint validates `^[0-9a-f]{64}$` to prevent path traversal; SPA fallback checks resolved paths stay inside `frontend/dist`. Not hardened for network exposure: CORS `*`, no auth, API key stored plaintext in SQLite. |
| **Concurrency** | SQLite WAL + `check_same_thread=False`; background run uses its own session; scheduler job `max_instances=1, coalesce=True`. Two simultaneous manual runs are not prevented. |
| **Observability** | Python `logging`; the persistent audit trail (state history, source-run errors, health alerts) is the primary diagnostic surface. |
| **Testability** | Connectors accept an injected `httpx.Client`; `PipelineRunner` accepts injected fetcher/resolver/extractor/connectors; tests use temp SQLite files. |

---

## 10. Known gaps & extension points

- **No schema migrations.** Adding columns requires a new DB or manual `ALTER TABLE`. Consider Alembic before the schema grows.
- **Generic connector "load more"/AJAX keys** (`pagination_mode`, `ajax_url`, `json_items_path`, …) are accepted by `/api/sources/test` and the domain collector, but `generic_config.py` currently only implements HTML selector paging, `page_url_template` and RSS.
- **Two schedule key sets** (`schedule_*` and `auto_scan_*`) are kept in sync for backward compatibility; prefer `auto_scan_schedule` + `schedule_time` in new code.
- **`tracker.profile_id`** exists but is not set; tracking is global, not per profile.
- **Long synchronous paths**: PDF upload runs inside the request; large e-papers with OCR can take minutes.
- **Adding a site connector**: subclass `BaseConnector`, decorate with `@register_connector("key")`, import it in `connectors/__init__.py`, add a row to `DEFAULT_SOURCES` in `db/seed.py`, and add a test with a mocked `httpx.Client`.
- **Adding an eligibility rule**: write an evaluator `(post, who, prefs, ref_date) -> CriterionCheck | None`, add a `RuleDefinition` to the default tuples, and add any needed field to `ExtractedPost` + `Post` + both extractors.
