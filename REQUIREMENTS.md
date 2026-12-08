# Job Radar: Requirements Specification

This document lists the functional and non-functional requirements of Job Radar v1. Each one has an ID, a priority, how it is verified, and its implementation status. The product context is in [PRD.md](PRD.md) and the implementation in [ARCHITECTURE.md](ARCHITECTURE.md).

**Priority:** P0 = must have · P1 = should have · P2 = nice to have
**Status:** ✅ implemented · ⚠️ partial · ❌ not implemented
**Verification:** T = automated test (`backend/tests/…`) · M = manual check · C = code inspection

---

## 1. Scanning and sources

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-SCAN-01 | The user can start a scan for an inclusive date range `[date_from, date_to]` over a chosen set of sources. If no sources are chosen, all enabled sources are used. | P0 | ✅ | T (`test_api_e2e`) |
| FR-SCAN-02 | The system rejects a scan where `date_from > date_to` with HTTP 400. | P0 | ✅ | C (`api/runs.py`) |
| FR-SCAN-03 | A scan runs in the background, and its progress (status, per-source counts) can be polled. | P0 | ✅ | M (RunScan polls every 2 s) |
| FR-SCAN-04 | For each source, the connector walks listings from newest to oldest until it sees an item older than `date_from`, and records a `BoundaryProof` (reached, stop reason, last page, oldest/newest date, cross-check source, page gaps). | P0 | ✅ | T (`test_completeness_audit`) |
| FR-SCAN-05 | A listing page that fails to load is recorded as a page gap, and the source run becomes INCOMPLETE. | P0 | ✅ | T (`test_pagination_gap_marks_run_incomplete`) |
| FR-SCAN-06 | When a source crawl had no errors and reached its boundary, the system re-lists the source once after processing and handles any listing it had not seen (`relist_diff_count`). | P1 | ✅ | C |
| FR-SCAN-07 | Built-in sources: Employment News, CU-Chayan, FreeJobAlert, SarkariResult, IndGovtJobs, FacultyTick, SciFellow, and a PDF Watch Folder. They are seeded on first start. | P0 | ✅ | T / C (`db/seed.py`) |
| FR-SCAN-08 | Each source only fetches from its exact allow-listed hostnames. Look-alike or clone domains are rejected. | P0 | ✅ | C (`is_host_exact_allowed`) |
| FR-SCAN-09 | The user can enable or disable any source. | P1 | ✅ | M |
| FR-SCAN-10 | The user can add a custom website with a listing URL and CSS selectors (item, title, link, optional date and date format), with pagination by next-page selector or `{page}` URL template, or with an RSS URL. | P1 | ✅ | T (`test_api_sources_and_add_website_test_preview`) |
| FR-SCAN-11 | Before saving a custom website, the user can run a live **Test Preview** that shows the parsed items and any errors. | P1 | ✅ | T |
| FR-SCAN-12 | Custom websites support AJAX / JSON "load more" pagination (`pagination_mode`, `ajax_url`, `json_items_path`, …). | P2 | ⚠️ keys are accepted but not used by `generic_config.py` | C |
| FR-SCAN-13 | The PDF Watch Folder only processes files matching the configured patterns (default `eneversion.nic.in_epaper_*.pdf`) and selects them by the edition date range in the filename. | P0 | ✅ | T (`test_pdf_and_dedupe`) |
| FR-SCAN-14 | A text-layer e-paper PDF is split into one sighting per advertisement, and printed official URLs are extracted. | P1 | ✅ | T |
| FR-SCAN-15 | The user can upload an Employment News or official notification PDF, which is processed as its own run (`trigger = pdf_upload`). | P1 | ✅ | M / C |
| FR-SCAN-16 | Optional automatic scans run daily or weekly (day and time configurable) over all enabled sources, covering `today − lookback_days … today`. | P2 | ✅ | C (`scheduler.py`) |

## 2. Per-advertisement pipeline

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-PIPE-01 | Every discovered advertisement moves through the states `DISCOVERED → LISTING_PAGE_READ → OFFICIAL_LINK_FOUND → OFFICIAL_DOC_DOWNLOADED → TEXT_EXTRACTED → POSTS_EXTRACTED → EVALUATED`, or ends in `FAILED`. | P0 | ✅ | T |
| FR-PIPE-02 | Each transition is stored with a timestamp, a note and evidence (URL, HTTP status, bytes, SHA-256, page and character counts). | P0 | ✅ | T / M (audit trail UI) |
| FR-PIPE-03 | Any error, including an unexpected exception, moves the ad to `FAILED` with a readable `failure_reason`. Ads are never dropped. | P0 | ✅ | T |
| FR-PIPE-04 | An infrastructure failure (fetch, link, extraction) never produces a `NOT_ELIGIBLE` verdict. | P0 | ✅ | T |
| FR-PIPE-05 | The system resolves an official page or PDF from an aggregator listing. "Official" means a host ending in `.gov.in .nic.in .ac.in .res.in .edu.in .org.in .ernet.in`, a host on the verified-institution list, or a domain added by the user, and not on the aggregator/social/shortener block-list. | P0 | ✅ | T / C |
| FR-PIPE-06 | When an official HTML page links to the detailed advertisement PDF, the resolver follows it one hop. | P1 | ✅ | C |
| FR-PIPE-07 | A listing with no reachable official link ends `FAILED`. | P0 | ✅ | T |
| FR-PIPE-08 | The raw bytes of each official document are stored under their SHA-256 and can be opened from the UI. | P0 | ✅ | T (artifacts endpoint) |
| FR-PIPE-09 | A PDF averaging fewer than 100 selectable characters per page is treated as scanned. It uses a sidecar OCR text file if one exists, else Gemini Vision OCR if configured, else it ends `FAILED: Scanned PDF requires OCR / Gemini API key`. | P0 | ✅ | T / C |
| FR-PIPE-10 | A multi-post advertisement is split into separate posts, each with title, organisation, advt no, vacancies (total and by category), pay level, start and last date, age limit, fee, selection process, location, apply URL, raw eligibility text and structured criteria. | P0 | ✅ | T (`test_multi_post_extraction_and_verdicts`) |
| FR-PIPE-11 | Evidence quotes are copied verbatim from the official text. | P0 | ✅ | T |
| FR-PIPE-12 | An ad from which 0 posts are extracted ends `FAILED`. | P0 | ✅ | C |
| FR-PIPE-13 | Ads with the same official document SHA-256, or the same normalised (organisation, advt no), are merged into one canonical ad, and every sighting is kept. | P1 | ✅ | T (two dedupe tests) |
| FR-PIPE-14 | Re-sighting an already `EVALUATED` ad does not download it again. It only attaches the sighting and refreshes evaluations. | P1 | ✅ | C |
| FR-PIPE-15 | The user can retry all `FAILED` ads of a run. Previously failed ads are also retried automatically when sighted again. | P1 | ✅ | C / M |
| FR-PIPE-16 | CAPTCHA, Cloudflare challenge and anti-bot walls are detected and the ad is marked `FAILED` with the reason. They are never bypassed. | P0 | ✅ | C (`detect_anti_bot`) |

## 3. Completeness audit

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-AUD-01 | Per source run, the system computes discovered, evaluated, failed, deduped and unprocessed counts, and `coverage % = 100 × evaluated / discovered`. | P0 | ✅ | T |
| FR-AUD-02 | A source run is `COMPLETE` only if the boundary was reached, there are no page gaps, no connector errors, no failed or unprocessed ads, and `discovered = evaluated + failed`. Otherwise it is `INCOMPLETE`, with reasons. | P0 | ✅ | T (`test_full_completeness_boundary_proof_and_exact_math`) |
| FR-AUD-03 | A run is `COMPLETE` only if every one of its source runs is `COMPLETE` and the ad accounting holds across the run. The run stores an `error_summary` when it is not. | P0 | ✅ | T (`test_clean_run_achieves_complete_100_percent`) |
| FR-AUD-04 | A run records eligible and needs-check counts for its profile. | P1 | ✅ | C |
| FR-AUD-05 | When a source returns 0 listings against a positive historical baseline, or has a crawl error, a health alert is raised. The baseline is updated as a rolling average. | P2 | ✅ | C |

## 4. Profiles and eligibility

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-ELIG-01 | A profile holds **Who I Am**: highest degree, degrees, subjects, marks %, exams, Ph.D., experience years, date of birth / age, category, PwBD, skills. It also holds **What I Want**: job types, preferred states, minimum pay level, keywords. | P0 | ✅ | T |
| FR-ELIG-02 | The user can upload a CV (PDF, DOCX or TXT). It is parsed into Who I Am (with Gemini or rule-based) and stored separately from manual edits. | P0 | ✅ | T (`test_cv_upload_parsing_txt_and_pdf`) |
| FR-ELIG-03 | Three match modes: `cv_only` (CV values only, no preferences), `manual_only` (manual values only, unspecified fields treated as unknown), `hybrid` (CV values overridden by manual values, plus preferences). | P0 | ✅ | T (`test_three_eligibility_modes_cv_manual_hybrid`) |
| FR-ELIG-04 | Eligibility criteria are checked: degree and subject (with degree hierarchy and subject synonyms), minimum marks, qualifying exam, Ph.D. (with NET exemption), essential experience, age limit with category relaxation (OBC +3, SC/ST +5, PwBD +10), vacancy available for the category, application deadline open. | P0 | ✅ | T |
| FR-ELIG-05 | Each criterion produces `pass`, `fail` or `check`, with the requirement, the candidate's value and a verbatim quote. | P0 | ✅ | T |
| FR-ELIG-06 | Verdict: any `fail` → `NOT_ELIGIBLE`; else any `check` → `NEEDS_CHECK`; else `ELIGIBLE`. The verdict has a one-line summary. | P0 | ✅ | T |
| FR-ELIG-07 | Ambiguous requirements (for example "relevant subject", or a relative deadline such as "within 30 days") give `check`, never `pass`. | P0 | ✅ | T |
| FR-ELIG-08 | Evaluations are cached per (post, profile, mode) and recomputed when the CV is re-uploaded. | P1 | ✅ | C |
| FR-ELIG-09 | The user can re-evaluate all jobs against ad-hoc filters without saving them (`evaluate-preview`). | P0 | ✅ | T / M |
| FR-ELIG-10 | New rules can be added as data (`RuleDefinition`, `build_declarative_rule`) without changing the engine. | P2 | ✅ | C |
| FR-ELIG-11 | The user can create, edit, delete and select multiple profiles, and the active profile is remembered. | P1 | ✅ | T / M |

## 5. Jobs, detail and tracker

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-JOB-01 | The jobs list has tabs Eligible, Needs Check, All Scanned and Saved / Applied, each with a count, plus a count of failed ads. | P0 | ✅ | T |
| FR-JOB-02 | Jobs can be searched by text (all words must match across title, organisation, advt no, location, pay level, eligibility text and ad title) and filtered by source and by date range (listed date or last date). Pagination is optional and there is no hidden row cap. | P0 | ✅ | C |
| FR-JOB-03 | A job card shows title, organisation, verdict, pay level, deadline with urgency, opening date, sources seen, and tracker badge. | P0 | ✅ | M |
| FR-JOB-04 | The job detail page shows the AI role overview (marked as AI-generated), key facts, official PDF / page / apply links, the cached local copy, the source websites where it was found, the match checklist with quotes, the official eligibility text, notes, and the ad's state audit trail. | P0 | ✅ | T / M |
| FR-JOB-05 | The user can set a job to saved, applied or dismissed and keep free-text notes. `applied_at` is stamped the first time it is marked applied. | P1 | ✅ | T |
| FR-JOB-06 | Coverage Proof shows, per run, a table of each source's boundary proof, pages walked, counts and coverage %, and a ledger of every ad with its state, links, post count and failure reason. | P0 | ✅ | M |

## 6. AI

| ID | Requirement | Pri | Status | Verif. |
|---|---|---|---|---|
| FR-AI-01 | Every feature works without an API key, using deterministic fallbacks. | P0 | ✅ | T (offline tests) |
| FR-AI-02 | With a key, Gemini is used for post extraction (structured JSON, temperature 0), CV parsing, role overviews and Vision OCR. | P1 | ✅ | C |
| FR-AI-03 | A failed or timed-out Gemini call falls back silently to the deterministic path and never fails the ad. | P0 | ✅ | C |
| FR-AI-04 | The role overview (summary, 3–5 day-to-day duties, career path) is always labelled AI-generated and kept apart from the official text. | P1 | ✅ | T / M |
| FR-AI-05 | The Gemini key and model can be set in Settings. The key is never returned unmasked by the API. | P1 | ✅ | T |

## 7. Non-functional requirements

| ID | Category | Requirement | Status |
|---|---|---|---|
| NFR-01 | Integrity | No silent loss: `discovered = evaluated + failed` holds for every completed run. | ✅ |
| NFR-02 | Ethics / compliance | Respect robots.txt, rate-limit requests (default 0.5 s per connector), keep strict TLS verification, never bypass CAPTCHA, login or paywalls. | ✅ |
| NFR-03 | Privacy | All data (profile, CV, documents) stays on the local disk. Only Gemini calls leave the machine, and only when a key is configured. | ✅ |
| NFR-04 | Security | Bind to `127.0.0.1`. The artifact endpoint is safe against path traversal. The API key is masked in responses. | ✅ (*open:* API key stored unencrypted; CORS `*`; no auth) |
| NFR-05 | Resilience | HTTP fetches retry (2 retries, backoff) except on deterministic 4xx. One connector crash only affects that source run. | ✅ |
| NFR-06 | Portability | Runs on Windows 10/11 with Python 3.12+ and Node 18+. Launchers are provided for cmd and PowerShell. | ✅ |
| NFR-07 | Performance | The jobs list returns all posts without a server-side cap. Pages under 1 s for a few thousand posts on a typical laptop. | ⚠️ not benchmarked; list builder loads all posts into memory |
| NFR-08 | Usability | Responsive layout (mobile nav row below `md`); clear verdict colours; tooltips and empty states. | ✅ |
| NFR-09 | Maintainability | Connectors are plug-ins (registry decorator); rules are data-driven; typed Pydantic schemas are shared across modules; the frontend has TypeScript types mirroring the API. | ✅ |
| NFR-10 | Testability | Network-free automated tests using injected HTTP clients and temporary databases. `pytest backend/tests` passes (16 tests). | ✅ |
| NFR-11 | Data lifecycle | The schema can evolve without losing data. | ❌ no migrations (`create_all` only) |
| NFR-12 | Observability | The persistent audit trail, source-run errors and health alerts are visible in the UI. | ✅ |

## 8. Out of scope (v1)

Multi-user accounts and authentication · cloud deployment · automated job applications · bypassing CAPTCHA, login or paywalls · private-sector job boards · e-mail, SMS or push notifications · mobile apps.

## 9. Open items

1. Implement AJAX / "load more" pagination in `generic_config` (FR-SCAN-12).
2. Add database migrations (NFR-11).
3. Encrypt the Gemini key at rest, and restrict CORS to the app's own origin (NFR-04).
4. Benchmark and, if needed, paginate the jobs list at the SQL level (NFR-07).
5. Run uploaded-PDF scans in the background, like web scans.
6. Track jobs per profile (`tracker.profile_id` exists but is unused).
