# CLAUDE.md

Guidance for Claude Code (and other contributors) working in this repository.

## What this is

Job Radar (on the `agniv_dev` branch) is a candidate-profile builder. A user either **uploads a resume**,
and the parser fills the profile form, or **fills the form manually**. Values filled from a resume stay
editable, and uncertain ones are flagged for review. The user then **finds jobs**: picks companies (built-in
directory or any careers-page URL) and searches their current openings. FastAPI + SQLite backend
(`backend/app`), React 19 + Vite + Tailwind SPA (`frontend/`).

The earlier job-scanner features (crawlers, pipeline, eligibility engine, job pages) were removed from
this branch to keep it focused. They are still in git history (commit `5d3f544`) and on `main`.

Read before larger changes: [docs/RESUME_PARSER.md](docs/RESUME_PARSER.md) (parser flow, API, accuracy),
[docs/JOB_SEARCH.md](docs/JOB_SEARCH.md) (job sources, detection, search, the phase plan),
[docs/PROFILE_FIELDS_SPEC.md](docs/PROFILE_FIELDS_SPEC.md) (the form, from Kaustab), and
[docs/DESIGN.md](docs/DESIGN.md) (UI tokens).

## Environment

- Windows. The shell is **PowerShell 5.1**: no `&&` (use `;`), and use `npm.cmd` rather than `npm`. Git Bash is also available.
- Python venv: `.venv\Scripts\python.exe`. Do not use the system Python.
- The server must run with `PYTHONPATH=backend`; imports are `app.*`. Tests get this from `pytest.ini`.
- Git: work on `agniv_dev` and bring in updates from `main`. Kaustab works on `k_dev` (the manual form).

## Commands (run from the repo root)

```powershell
.venv\Scripts\python.exe -m pytest -q                         # 192 tests, offline (network blocked), ~15 s
cd backend; ..\.venv\Scripts\python.exe -m tests.resume_eval  # per-field accuracy on 14 sample resumes
$env:PYTHONPATH = "backend"; .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
npm.cmd --prefix frontend run dev                             # :5173, proxies /api to :8000
npm.cmd --prefix frontend run build                           # tsc type check + production build
scripts\start_job_radar.bat                                   # single server on :8000
```

After backend changes, run pytest, and also `ruff check backend --select F` (cheap check for undefined or unused names).
After parser changes, also run `tests.resume_eval`. After frontend changes, run the build: the server on
`:8000` only shows UI changes after `npm.cmd --prefix frontend run build`, and the browser may need a
hard refresh (Ctrl+Shift+R).

## Code map

```
backend/app/
  main.py            FastAPI app, lifespan (init_db), /api/health, SPA serving
  config.py          paths, env vars, git-ignored .env loading (skipped under pytest)
  schemas.py         ProfileWhoIAm (facts + `details` = the saved form), ProfileWhatIWant, MatchMode
  api/               resume.py (/api/resume: parse, options, profile form get/save), profiles.py (/api/profiles),
                     jobs.py (/api/companies: directory, selection, custom careers URL; /api/jobs: search, detail, insights),
                     alerts.py (/api/alerts: saved searches, new-job counts, hourly background check)
  jobs/              models.py (JobItem, SourceSpec, Query) Â· http.py (client, retries, per-site limits, public-URL + robots checks) Â·
                     text.py (HTMLâ†’text, dates, location matching) Â· detect.py (careers URL â†’ platform) Â·
                     connectors/ (ats.py: Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Amazon Â·
                     page.py: any careers page via JSON-LD or Gemini Â· feeds.py: government/academic RSS feeds Â·
                     boards.py: Adzuna, Jooble, Google Jobs via SerpApi Â· notices.py: official recruitment notice boards and job-board list pages Â·
                     apis.py: Remotive, Arbeitnow, Remote OK, Himalayas, Jobicy, Working Nomads, UN, HN, USAJOBS, MyCareersFuture) Â·
                     skills.py (skill vocabulary) Â· matching.py (job features, match score) Â·
                     insights.py (key points, strengths, gaps, resume tips; Gemini optional) Â·
                     logos.py (company logos, cached in data/logos) Â·
                     verify.py (finds and reads each job's official advertisement; background checker) Â·
                     eligibility.py (rules from the advertisement, checked against the profile) Â·
                     service.py (refresh with caching, save, search + filters, one entry per job, job detail) Â·
                     companies.json (directory, only sources checked live) Â· companies_recheck.json (careers pages still to check) Â· sites.json (every site in JOB_RADAR_JOB_SOURCES.md)
  resume/            text.py (PDF/DOCX/TXT â†’ text) Â· sections.py (headings) Â· personal.py Â· education.py Â·
                     experience.py Â· lists.py (exams, certs, skills, languages, publications, ...) Â·
                     rules.py (rule parser) Â· ai.py (Gemini reading) Â· merge.py (AI + rules, grounding) Â·
                     form.py (â†’ the spec's form: dropdowns, confidence, warnings) Â· derive.py (form â†’ facts) Â·
                     taxonomy.py (degree/exam/city lists) Â· parser.py (entry point) Â· models.py
  ai/provider.py     AI wrapper: Gemini first (a busy model retries once on GEMINI_BACKUP_MODEL), then the NVIDIA fallback (ai/nvidia.py, NVIDIA_API_KEY);
                     returns None (rules take over) when neither is set up or both fail
  db/                database.py, models.py (Profile, Setting, Company, ProfileCompany, JobPosting, JobInsight, SavedSearch)
backend/tests/       conftest.py (no keys, no network, temp SQLite) Â· test_resume_parser.py Â· test_jobs.py Â· test_matching.py Â· test_insights.py Â· test_phase4.py Â· test_ai_fallback.py Â· test_verify.py Â· test_sources.py Â·
                     resume_samples.py Â· resume_eval.py
frontend/src/        App.tsx Â· auth.ts (Supabase sign-in) Â· searchCache.ts (saved searches in IndexedDB, cleared on sign-out) Â·
                     data/profileOptions.ts (manual-form menus, from JOB_RADAR_FIELD_OPTIONS.md) Â· api/client.ts Â· types/api.ts Â· pages/ (Welcome, ProfileFormPage, JobsPage) Â·
                     components/Layout.tsx Â· components/form/fields.tsx Â· components/jobs/ (CompanyPicker, JobDetailPanel,
                     CompanyLogo, Filters (filter window, applied-filter tags, days slider), SourceChooser (where to look + time range), Official, AllSites, Match, Insights)
```

## Invariants: do not break these

1. **AI is optional.** Every Gemini call goes through `AIProvider` and has the rule-based fallback. Tests
   must pass with no API key and no network (`conftest.py` hides every key source, including the real DB).
2. **Never invent.** AI values for name, email, phone and institute must be found in the resume text
   (`merge._grounded`); anything else stays empty for the user to fill.
3. **Manual-only fields stay manual.** Category, PwD, ex-serviceman, widow and government-servant fields are
   never auto-filled. A stated value goes into `FormFill.suggestions` only.
4. **The user has the last word.** Everything filled is editable; uncertain values are listed in
   `needsVerification` and shown with a Check marker.
5. **AI keys are developer-only.** `GEMINI_API_KEY` and the fallback `NVIDIA_API_KEY` come from the environment or `.env`. Never show it,
   mention Gemini/AI in the user-facing UI, or add an endpoint that returns or sets it. Never log it.
6. **Job sources are read politely.** Only public job feeds and pages; an honest user agent (no browser
   impersonation); robots.txt is respected for pages read directly; user-supplied URLs must be public
   (no local/private addresses); a site that fails is left alone for 15 minutes. No LinkedIn/Naukri/Indeed
   scraping. Requests go through `http.request`, which keeps each site's limit (`site_gate`: at most 2 at
   once, 0.3 s apart, and a shared pause when a site answers 429) however many companies are read in
   parallel. Job-board keys (`ADZUNA_*`, `JOOBLE_API_KEY`, `SERPAPI_KEY`) are developer-only, like the Gemini key.

## Conventions

- Python: `from __future__ import annotations`, full type hints, SQLAlchemy 2.0 `Mapped[...]`, Pydantic v2.
  The form models in `resume/form.py` serialise as camelCase (the spec's names).
- Sessions: API handlers use `Depends(get_db)`; background code looks up `database.SessionLocal` at call time.
- A new form field must be added to `resume/form.py` (model + `build_form`), `derive.form_to_resume`,
  `frontend/src/types/api.ts` (+ `emptyForm`), and `ProfileFormPage.tsx`. If the parser should fill it,
  also add it to `resume/models.py`, the rule extractor, the Gemini prompt in `resume/ai.py`, and `merge.py`.
- A new parser rule needs a sample (or expectation) in `tests/resume_samples.py`; keep `resume_eval` at 100%.
- Frontend: function components and hooks, no state library. Use `api.*` and the shared classes in
  `index.css` (`.card`, `.btn-*`, `.input-field`, `.label-text`).
- Schema changes: there are **no migrations** (`create_all` only). Prefer JSON inside existing columns
  (the form is stored in `who_i_am_json.details`). The user's existing `data/job_radar.db` still contains
  the old scanner tables; leave them alone.

## Gotchas

- `data/` holds the user's real database. It is git-ignored. Do not wipe or rewrite it.
- Legacy `.doc` files are rejected (400) with a message to save as DOCX/PDF.
- Scanned PDFs and images need a Gemini key; without one the parser returns a warning, not an error.
- When writing Python through a shell heredoc, use raw strings for regexes: a non-raw `"\b"` becomes a
  backspace character and silently breaks the pattern.
