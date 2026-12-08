# CLAUDE.md

Guidance for Claude Code (and other contributors) working in this repository.

## What this is

Job Radar is a local, single-user recruitment scanner for Indian government, academic, PSU and research jobs. It has a FastAPI + SQLite backend (`backend/app`) and a React 19 + Vite + Tailwind SPA (`frontend/`). It crawls listing sites, resolves each ad to its **official** notification, extracts posts, evaluates eligibility in 3 modes with verbatim evidence, and proves completeness per scan.

Read before larger changes (all in `docs/`): [ARCHITECTURE.md](docs/ARCHITECTURE.md) (system internals), [REQUIREMENTS.md](docs/REQUIREMENTS.md) (IDs and status), [PRD.md](docs/PRD.md), [DESIGN.md](docs/DESIGN.md) (UI tokens and patterns), [docs/source_probe.md](docs/source_probe.md) (findings per site).

## Environment

- Windows. The shell is **PowerShell 5.1**: no `&&` (use `;`), and use `npm.cmd` rather than `npm` (ExecutionPolicy). Git Bash is also available.
- Python venv: `.venv\Scripts\python.exe` (Python 3.14). Do not use the system Python.
- The server must run with `PYTHONPATH=backend`; imports are `app.*`. Tests get this from `pytest.ini`.
- Git: work on your own branch (e.g. `agniv_dev`), bring in updates from `main`.

## Commands (run from the repo root)

```powershell
# Backend tests (16 tests, network-free, ~5 s)
.venv\Scripts\python.exe -m pytest -q

# Run one test
.venv\Scripts\python.exe -m pytest backend\tests\test_eligibility_modes.py -k three_eligibility -q

# Dev server (API on :8000, docs at /docs)
$env:PYTHONPATH = "backend"; .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Frontend dev (:5173, proxies /api → :8000) / type-check + production build
npm.cmd --prefix frontend run dev
npm.cmd --prefix frontend run build

# Install everything (venv, backend + frontend deps, frontend build)
scripts\setup.bat

# Or by hand
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm.cmd --prefix frontend install

# Launch the app (single server on :8000)
scripts\start_job_radar.bat
```

Bash equivalent: `.venv/Scripts/python.exe -m pytest -q`.

After backend changes, run pytest. After frontend changes, run `npm.cmd --prefix frontend run build`; it runs `tsc -b`, so it is the type check. No linter or formatter is configured; `ruff check backend --select F` (undefined/unused names) is clean and is a cheap check after moving code.

## Code map

```
backend/app/
  main.py            FastAPI app, lifespan (init_db + seed + scheduler), /api/health, /api/artifacts, SPA serving
  config.py          paths, env vars, OFFICIAL_DOMAIN_SUFFIXES
  schemas.py         shared Pydantic models + enums (AdState, Verdict, MatchMode, RunStatus, ...)
  api/               routers: jobs, runs, profiles, sources, tracker, settings
  connectors/        base.py (BaseConnector), registry.py (@register_connector), urls.py (domain allow-list,
                     official-domain check), parsing.py (HTML/RSS/sitemap, anti-bot); 7 site connectors,
                     pdf_watch, generic_config
  pipeline/          fetcher → official_resolver → extractor → dedupe → runner; auditor
  eligibility/       rules.py (RuleDefinition + default rule lists), criteria.py (eligibility evaluators),
                     preferences.py (What-I-Want evaluators), taxonomy.py (degrees/subjects/exams/cities),
                     evidence.py, engine.py (3-mode resolution, verdict)
  ai/                provider.py (Gemini or None), post_extractor.py (Gemini path + dispatcher),
                     deterministic_post_extractor.py (regex fallback), cv_parser, summariser
  db/                database.py, models.py, seed.py (idempotent)
  storage/files.py   SHA-256 artifact store
  utils/dates.py     parse_date_flexible, normalize_date_str (shared date parsing)
  scheduler.py       APScheduler daily/weekly auto-scan
backend/tests/       conftest.py (temp SQLite), fixtures.py (sample ads/HTML), 4 test modules
frontend/src/        App.tsx routes · context/AppContext · api/client.ts · types/api.ts · pages/ ·
                     components/ (shared) · components/profile/ (Profile page sections)
docs/                ARCHITECTURE, PRD, REQUIREMENTS, DESIGN, source_probe
scripts/             setup.bat, start_job_radar.bat / .ps1
```

## Invariants: do not break these

1. **No silent drops.** Every sighting becomes an `Advertisement` that ends `EVALUATED` or `FAILED` with a `failure_reason`. Wrap new pipeline steps so exceptions become `FAILED`. Change state only through `Advertisement.record_transition()`.
2. **Failures are never verdicts.** Fetch, link, OCR and extraction problems must not produce `NOT_ELIGIBLE`.
3. **COMPLETE means proven.** Run and source-run status and counters are set **only** by `CompletenessAuditor`. Do not set `status="COMPLETE"` or increment counters anywhere else. A connector must report `BoundaryProof.reached=False` and/or `page_gaps`/`errors` when it cannot prove that it walked past `date_from`.
4. **Official sources only.** Verdicts come from documents on official domains (`config.OFFICIAL_DOMAIN_SUFFIXES`, `VERIFIED_INSTITUTION_DOMAINS`, or the `verified_official_domains` setting). Never add aggregator domains to the allow-list.
5. **Evidence is verbatim.** `evidence_quotes` and `CriterionCheck.evidence_quote` must be text copied from the source document. Uncertain → `status="check"` (Needs Check), never `pass`.
6. **AI is optional.** Every Gemini call goes through `AIProvider` (which returns `None` on failure or when no key is set) and needs a deterministic fallback. Tests must pass with no API key and no network.
7. **Polite crawling.** Exact host allow-lists, robots.txt, throttling, strict TLS. Never add CAPTCHA or anti-bot bypasses, `verify=False`, or login/paywall workarounds.
8. **AI content is labelled.** Role overviews are `is_ai_generated=True` and shown in a separate, labelled UI section.

## Conventions

- Python: `from __future__ import annotations`, full type hints, SQLAlchemy 2.0 `Mapped[...]` style, Pydantic v2. Nested data goes in `*_json` text columns with getter/setter helpers on the model.
- Sessions: API handlers use `Depends(get_db)`. Background work opens its own session via `database.SessionLocal()` (look it up on the module at call time; `from app.db.database import SessionLocal` freezes the binding and escapes the test DB). The pipeline commits after each sighting.
- Connectors: subclass `BaseConnector`, decorate with `@register_connector("key")` (from `connectors/registry.py`), import the class in `connectors/__init__.py`, and seed it in `db/seed.py::DEFAULT_SOURCES`. Use `self.fetch_url()` (it applies domain, robots and throttle checks) and accept an injected `http_client` for tests.
- Eligibility rules: an evaluator `(post, who, prefs, ref_date) -> CriterionCheck | None` written in `criteria.py` or `preferences.py` and registered as a `RuleDefinition` in `rules.py` (`DEFAULT_ELIGIBILITY_RULES` / `DEFAULT_PREFERENCE_RULES`). A new extracted field must be added to `ExtractedPost`, the `Post` model and `to_/from_extracted_post`, **both** extractors (Gemini prompt + deterministic), and `frontend/src/types/api.ts`.
- Schema changes: there are **no migrations** (`create_all` only). A new column does not appear in an existing `data/job_radar.db`. Tell the user, and do not delete their DB without asking.
- Frontend: function components and hooks, no state library. Use `api.*` from `api/client.ts` and the types from `types/api.ts`. Style with the shared classes in `index.css` (`.card`, `.btn-primary|accent|secondary|ghost`, `.input-field`, `.label-text`) and the semantic colours in DESIGN.md (emerald = eligible/complete, amber = needs check, rose = not eligible/failed, indigo = accent/AI).
- Settings: two schedule key sets (`schedule_*` and `auto_scan_*`) are kept in sync by `api/settings.py`. Update both or go through that endpoint.

## Gotchas

- `data/` holds the user's real database, downloaded documents and uploads. It is git-ignored. Do not wipe or rewrite it. Tests use temp databases through `conftest.py`.
- The default watch folder `d:\Downloads` holds the user's personal files. `pdf_watch` must only touch files matching its patterns.
- `employmentnews.gov.in` has an expired TLS certificate, so that source is **expected** to show INCOMPLETE. This is not a bug to "fix" by disabling verification.
- Employment News e-paper PDFs are image-only and need Gemini OCR or a `<name>.ocr.txt` sidecar.
- `/api/runs/upload-pdf` runs synchronously inside the request. `/api/runs` runs in a background task; pass `sync=true` to block (the tests do this).
- `generic_config` accepts AJAX "load more" keys in `/api/sources/test` but does not implement them yet.
- The Gemini key is stored as plaintext in the `settings` table. Never log it or echo it unmasked.
- After editing frontend code, the single-server mode (`:8000`) only shows the change after `npm.cmd --prefix frontend run build`.
