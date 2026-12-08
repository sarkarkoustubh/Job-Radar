# Job Radar

A local-first recruitment scanner and eligibility matcher for Indian government, academic, PSU, and research jobs.

Job Radar visits **every advertisement** published in your chosen date range across configured websites and local Employment News PDFs, follows each listing to the **official organisation website or notification PDF**, extracts all posts and key facts, evaluates them against your profile (**CV Only**, **Manual Filters**, or **Hybrid**), and proves mathematically that **zero advertisements were skipped silently**.

---

## Key Features

- **Zero-Skip Completeness Proof**:
  - Walks listing pages newest-to-oldest until an item dated strictly before `From Date` is reached (`BoundaryProof`).
  - Detects pagination gaps; any failed listing page marks the website run **INCOMPLETE**.
  - Every discovered advertisement moves through a strict state machine (`DISCOVERED -> LISTING_PAGE_READ -> OFFICIAL_LINK_FOUND -> OFFICIAL_DOC_DOWNLOADED -> TEXT_EXTRACTED -> POSTS_EXTRACTED -> EVALUATED` or `FAILED`), with exact accounting: `discovered == evaluated + failed`.
  - Aggregator pages without a reachable official `.gov.in` / `.nic.in` / `.ac.in` / `.res.in` / institution link are marked **FAILED** (never silently dropped or marked Not Eligible).
  - Scanned PDFs (`< 100` chars/page) trigger OCR (Gemini Vision when configured) or fail explicitly instead of misreading blank text.
- **Cross-Website De-duplication**: Overlapping listings pointing to the same official PDF SHA-256 or `(organisation, advt_no)` are parsed once while keeping all source sightings.
- **Three Eligibility Modes**:
  - **CV Only**: Upload a `.pdf`, `.docx`, or `.txt` CV to extract your profile.
  - **Manual Filters Only**: Filter by degrees, subjects, marks %, exams (NET/GATE/SET), Ph.D., experience, age, category, and preferences without needing a CV.
  - **Hybrid**: Start from your CV and apply manual overrides and preference filters.
  - Every criterion shows `✓` / `✗` / `?` alongside the **verbatim quoted line from the official PDF**. Ambiguous criteria go to **Needs Check**.
- **AI Role Overview**: Plain-English summary of day-to-day duties and career path (clearly badged as AI-generated; deterministic offline fallback works without an API key).
- **Tier-1 Sources + No-Code Website Addition**:
  - Built-in sources: Employment News (+ local PDF watch folder `d:\Downloads`), CU-Chayan, FreeJobAlert, SarkariResult, IndGovtJobs, FacultyTick, and SciFellow.
  - Add any new website from the UI using CSS selectors and test it live with **Test Preview** before saving.
- **No CAPTCHA / Login Bypass**: Paid/CAPTCHA-protected Employment News e-papers (`eneversion.nic.in`) are ingested strictly from your local watch folder or drag-and-drop upload.

---

## Project Layout

```text
job-radar/
├── backend/
│   ├── app/
│   │   ├── ai/            # Gemini provider + offline fallback, post extractor, CV parser, role summariser
│   │   ├── api/           # FastAPI REST endpoints (/api/jobs, /api/runs, /api/profiles, /api/sources, ...)
│   │   ├── connectors/    # Tier-1 connectors, generic CSS-selector connector, PDF watch-folder connector
│   │   ├── db/            # SQLAlchemy 2.0 SQLite models & idempotent seeder
│   │   ├── eligibility/   # Data-driven 3-mode rules & evaluation engine
│   │   ├── pipeline/      # Fetcher, official link resolver, PDF/OCR extractor, dedupe, auditor, runner
│   │   ├── storage/       # Content-addressed SHA-256 artifact store
│   │   └── main.py        # FastAPI application entrypoint
│   ├── tests/             # Pytest suite (completeness, eligibility modes, PDF/dedupe, API E2E)
│   └── requirements.txt
├── frontend/              # React + TypeScript + Vite + Tailwind CSS web app
├── data/                  # Local SQLite database (job_radar.db) & SHA-256 artifacts (created on run)
└── docs/                  # Source probe notes
```

---

## Prerequisites

- **Python 3.12+** (project virtual environment located at `.venv`)
- **Node.js 18+ / npm**
- *(Optional)* A **Gemini API key** from Google AI Studio for enhanced LLM extraction, OCR of scanned PDFs, and richer AI Role Overviews. Everything also runs offline using deterministic fallback logic when no key is set.

---

## Setup & Installation (Windows PowerShell 5.1)

> **Windows PowerShell Note:** If `npm.ps1` is blocked by ExecutionPolicy on Windows, always invoke `npm.cmd` instead of bare `npm`, and separate commands with `;` rather than `&&`.

### 1. Backend Setup

```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 2. Frontend Setup

```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

---

## Running the App

### Option A: Single-Server Mode (Backend serves built Frontend)

After running `npm.cmd --prefix frontend run build`, start FastAPI:

```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser. Interactive API docs are at **http://127.0.0.1:8000/docs**.

### Option B: Development Mode (Hot-Reload Frontend + Backend)

In **Terminal 1** (Backend):
```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In **Terminal 2** (Frontend — proxies `/api` to `http://127.0.0.1:8000`):
```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
npm.cmd --prefix frontend run dev
```

Open **http://localhost:5173**.

---

## Configuration

You can configure these either in the **Settings** page (`/settings`) or via environment variables:

| Setting / Env Var | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(empty)* | Optional Google Gemini API key for LLM extraction, OCR, and AI Role Overviews |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `JOB_RADAR_WATCH_DIR` | `d:\Downloads` | Folder scanned for downloaded Employment News PDFs (`eneversion.nic.in_epaper_*.pdf`) |
| `JOB_RADAR_DATA_DIR` | `./data` | Directory for `job_radar.db` and `artifacts/` |
| `JOB_RADAR_DATABASE_URL` | `sqlite:///.../data/job_radar.db` | Override SQLite database URL |

---

## Running Tests

### Backend Test Suite (pytest)

```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Frontend TypeScript & Production Build Check

```powershell
cd "C:\Users\KOUSTUBH SARKAR\.gemini\antigravity\scratch\job-radar"
npm.cmd --prefix frontend run build
```
