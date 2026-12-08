# Job Radar

A local-first recruitment scanner and eligibility matcher for Indian government, academic, PSU and research jobs.

For a date range you choose, Job Radar walks every advertisement listed on the configured websites and in Employment News PDFs. It follows each listing to the official organisation page or notification PDF, extracts every post and its key facts, and checks them against your profile in one of three modes: **CV Only**, **Manual Filters** or **Hybrid**. It also keeps an auditable completeness ledger, so you can see that no advertisement was skipped silently: every one ends as `EVALUATED` or as `FAILED` with a stated reason.

It runs entirely on your machine: a FastAPI backend with a SQLite database, and a React web UI. A Gemini API key is optional; without one, rule-based extraction and summaries are used.

> More documentation: [PRD.md](docs/PRD.md) · [REQUIREMENTS.md](docs/REQUIREMENTS.md) · [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [DESIGN.md](docs/DESIGN.md) · [docs/source_probe.md](docs/source_probe.md) · [CLAUDE.md](CLAUDE.md) (contributor/agent guide)

---

## Key Features

- **Completeness proof per website**
  - Each connector walks listing pages from newest to oldest until it reaches an item dated before `From Date`. This is recorded as a `BoundaryProof`.
  - Pagination gaps, connector errors or an unproven boundary mark that website's run as **INCOMPLETE**.
  - Every advertisement goes through a strict state machine:
    `DISCOVERED → LISTING_PAGE_READ → OFFICIAL_LINK_FOUND → OFFICIAL_DOC_DOWNLOADED → TEXT_EXTRACTED → POSTS_EXTRACTED → EVALUATED`, or `FAILED` with a reason. A run is **COMPLETE** only when `discovered == evaluated`, with no failed or unprocessed ads, no pagination gaps and no connector errors.
  - When a source's crawl succeeds, it is re-listed once after processing. Any listing that appeared mid-run is picked up (`relist_diff_count`).
  - A **health alert** is raised when a website suddenly returns 0 listings against its historical baseline.
- **Official sources only**
  - Aggregator pages must lead to an official link: a domain ending in `.gov.in`, `.nic.in`, `.ac.in`, `.res.in`, `.edu.in`, `.org.in` or `.ernet.in`, or one on the built-in verified-institution list (e.g. `ibps.in`, `sbi.co.in`, `ntpc.co.in`). Extra domains can be added through the `verified_official_domains` setting. If no official link is found, the ad is marked **FAILED**. It is never dropped silently and never marked "Not Eligible" instead.
  - Scanned PDFs (fewer than 100 selectable characters per page) are OCR'd with Gemini Vision when a key is configured. Without a key they fail explicitly rather than being misread.
  - CAPTCHA, Cloudflare and other anti-bot walls are detected and recorded as failures. They are never bypassed.
- **Cross-website de-duplication**: listings that point to the same official document (same SHA-256) or the same normalised `(organisation, advt_no)` are parsed once. Every source sighting is still kept.
- **Three eligibility modes**
  - **CV Only**: upload a `.pdf`, `.docx` or `.txt` CV and your profile is extracted from it.
  - **Manual Filters**: set degrees, subjects, marks %, exams (NET/GATE/SET), Ph.D., experience, age, category/PwBD and preferences without a CV.
  - **Hybrid**: your CV values, overridden by manual edits, plus the preference filters.
  - Each criterion shows Match / Mismatch / Verify, with the **verbatim line quoted from the official ad**. Anything ambiguous makes the verdict **Needs Check**.
- **AI Role Overview**: a plain-English summary of the post's day-to-day duties and career path, clearly labelled as AI-generated. A rule-based fallback works offline.
- **Tracker**: save a job, mark it applied or dismissed, and keep personal notes on it.
- **Built-in sources**: Employment News, CU-Chayan, FreeJobAlert, SarkariResult, IndGovtJobs, FacultyTick and SciFellow, plus a local **PDF Watch Folder** for Employment News e-paper PDFs.
- **Add websites without code**: add any listing site from the UI with CSS selectors (or an RSS URL). **Test Preview** tries the configuration live before you save it.
- **Auto-scan schedule**: optional daily or weekly background scans of all enabled websites, with a configurable look-back window.
- **No CAPTCHA or login bypass**: the paid or CAPTCHA-protected Employment News e-paper (`eneversion.nic.in`) is only read from your local watch folder or from a PDF you upload.

---

## Project Layout

```text
job-radar/
├── backend/
│   ├── app/
│   │   ├── ai/            # Gemini provider + offline fallback, post extractor, CV parser, role summariser
│   │   ├── api/           # FastAPI routers: jobs, runs, profiles, sources, tracker, settings
│   │   ├── connectors/    # 7 Tier-1 connectors, generic CSS-selector connector, PDF watch-folder connector
│   │   ├── db/            # SQLAlchemy 2.0 models (SQLite), engine/session, idempotent seeder
│   │   ├── eligibility/   # Data-driven eligibility & preference rules + 3-mode engine
│   │   ├── pipeline/      # Fetcher, official-link resolver, PDF/OCR extractor, dedupe, auditor, runner
│   │   ├── storage/       # Content-addressed SHA-256 artifact store
│   │   ├── utils/         # Framework-free helpers (date parsing)
│   │   ├── config.py      # Paths, env vars, official domain suffixes
│   │   ├── schemas.py     # Shared Pydantic models & enums (AdState, Verdict, MatchMode, ...)
│   │   ├── scheduler.py   # APScheduler daily/weekly auto-scan
│   │   └── main.py        # FastAPI app entrypoint (also serves the built SPA)
│   ├── tests/             # Pytest suite (completeness, eligibility modes, PDF/dedupe, API E2E)
│   ├── requirements.txt       # Runtime dependencies
│   └── requirements-dev.txt   # + test tooling (pytest)
├── frontend/              # React 19 + TypeScript + Vite 6 + Tailwind CSS 3 SPA
├── data/                  # Runtime only (git-ignored): job_radar.db, artifacts/, uploads/
├── docs/                  # ARCHITECTURE, PRD, REQUIREMENTS, DESIGN, source probe report
├── scripts/
│   ├── setup.bat              # One-time setup: venv + backend deps + frontend deps + build
│   ├── start_job_radar.bat    # One-click launcher (Windows cmd)
│   └── start_job_radar.ps1    # One-click launcher (PowerShell)
├── pytest.ini             # Test config (sets pythonpath=backend)
└── CLAUDE.md              # Contributor / AI-assistant guide
```

---

## Prerequisites

- **Python 3.12 or newer** (the project `.venv` is currently built on Python 3.14)
- **Node.js 18 or newer, with npm**
- *(Optional)* a **Gemini API key** from Google AI Studio, for LLM post extraction, OCR of scanned PDFs, CV parsing and richer role overviews. Everything else works offline with the rule-based fallback.

---

## Setup (Windows PowerShell)

> If PowerShell blocks `npm.ps1` (ExecutionPolicy), run `npm.cmd` instead of `npm`. Windows PowerShell 5.1 has no `&&`; use `;`.

Run all commands from the project root folder (`job-radar/`).

**Quick setup:** run `scripts\setup.bat` once. It does steps 1 and 2 below for you.

### 1. Backend

```powershell
# Create the virtual environment once, if .venv does not exist yet
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

### 2. Frontend

```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

---

## Running the App

### Option A: One-click launcher

Build the frontend first (step 2 above), then run:

```powershell
.\scripts\start_job_radar.ps1    # options: -Port 8000 -BindHost 127.0.0.1 -NoBrowser
```

or double-click `scripts\start_job_radar.bat` (pass `--no-browser` to skip opening the browser).

The launcher starts the server at **http://127.0.0.1:8000** and opens your browser there.

### Option B: Single server, manual start

```powershell
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The interactive API docs are at **http://127.0.0.1:8000/docs**.

FastAPI serves the UI from `frontend/dist`. If you have not built it, only the API is available.

### Option C: Development mode (hot reload)

Terminal 1 (backend):

```powershell
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (frontend; Vite proxies `/api` to `http://127.0.0.1:8000`):

```powershell
npm.cmd --prefix frontend run dev
```

Open **http://localhost:5173**.

On first start the database is created and seeded with a default profile ("M.Sc. Mathematics Fresher (NET/GATE)"), the 7 built-in websites plus the PDF Watch Folder, and default settings.

---

## Using Job Radar

1. **Profile**: upload your CV or fill in *Who I Am* (eligibility facts) and *What I Want* (preferences). Pick the match mode.
2. **Run Scan**: pick a date range and websites, then start the scan. Progress updates live. You can also upload an Employment News or official notification PDF directly.
3. **Jobs**: browse the Eligible, Needs Check, All Scanned and Saved / Applied tabs. The filter drawer re-evaluates every job against ad-hoc filters without saving them to your profile.
4. **Job detail**: AI role overview, key facts, official PDF, cached local copy and apply links, the criterion checklist with quotes from the ad, the official eligibility text, notes, and the ad's full state-machine audit trail.
5. **Coverage Proof**: per-website boundary proof and coverage %, plus a ledger of every scanned ad. **Retry failed** re-runs every `FAILED` ad in a run.
6. **Websites**: turn sources on or off and add custom websites.
7. **Settings**: Gemini key and model, PDF watch folder, auto-scan schedule.

---

## Configuration

Most settings can be changed on the **Settings** page (`/settings`); values saved there go into the database and take precedence. Environment variables provide the defaults:

| Env var | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | *(empty)* | Optional Gemini API key (LLM extraction, OCR, CV parsing, role overviews) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `JOB_RADAR_WATCH_DIR` | `d:\Downloads` | Folder scanned for Employment News e-paper PDFs (`eneversion.nic.in_epaper_*.pdf`) |
| `JOB_RADAR_DATA_DIR` | `./data` | Folder for the database, `artifacts/` and `uploads/` |
| `JOB_RADAR_DB_PATH` | `<data>/job_radar.db` | SQLite file path |
| `JOB_RADAR_ARTIFACTS_DIR` | `<data>/artifacts` | SHA-256 document store |
| `JOB_RADAR_DATABASE_URL` | `sqlite:///<db path>` | Full SQLAlchemy URL override |

> The Gemini key entered in Settings is stored **unencrypted** in the local SQLite database (`data/job_radar.db`). The API only returns it masked. Keep the `data/` folder private.

---

## Running Tests

### Backend (pytest)

```powershell
.venv\Scripts\python.exe -m pytest -v
```

`pytest.ini` sets the import path, so no `PYTHONPATH` is needed for tests.

The 16 tests cover the completeness audit, the eligibility modes, PDF parsing and de-duplication, and the API end to end. They use a temporary SQLite database and injected or mocked HTTP clients, so they need no network access. One test reads a real Employment News PDF from `d:\Downloads` and is skipped when that file is absent.

### Frontend (type check and production build)

```powershell
npm.cmd --prefix frontend run build
```

---

## Limitations

- Single-user, local tool: no login, CORS is open, and it should only listen on `127.0.0.1`.
- `employmentnews.gov.in` currently fails strict TLS verification (expired certificate), so that web source reports **INCOMPLETE**. Use the PDF Watch Folder or PDF upload for Employment News. See [docs/source_probe.md](docs/source_probe.md).
- Employment News e-paper PDFs are image-only. They need a Gemini key for OCR, or a sidecar OCR text file placed next to the PDF (`<name>.ocr.txt` or `<name>.txt`).
- There are no database migrations: tables are created with `create_all`. Changing an existing column requires deleting `data/job_radar.db`, which loses all data, or migrating it by hand.
