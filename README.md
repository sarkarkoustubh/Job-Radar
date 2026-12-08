# Job Radar

Build your candidate profile in two ways: **upload your resume** and let the parser fill the form, or
**fill it manually**. Every field read from the resume stays editable, and uncertain values are marked
for you to check before saving.

Then **find jobs**: pick companies from the built-in directory (or paste any company's careers page) and
search their current openings in one place, with full job descriptions.

The parser works for any field (engineering, science, arts, commerce, law, medicine, nursing,
teaching, design, trades, ...) and reads PDF (including two-column layouts), DOCX (including tables),
TXT, and, with a Gemini key, scanned resumes and photos.

It runs on your machine: a FastAPI backend with SQLite, and a React web UI. A Gemini API key is
optional; the built-in parser works offline.

> More: [docs/RESUME_PARSER.md](docs/RESUME_PARSER.md) (how parsing works, API, accuracy) ·
> [docs/JOB_SEARCH.md](docs/JOB_SEARCH.md) (job sources, careers-page detection, search) ·
> [docs/PROFILE_FIELDS_SPEC.md](docs/PROFILE_FIELDS_SPEC.md) (the form fields) ·
> [docs/DESIGN.md](docs/DESIGN.md) (UI) · [CLAUDE.md](CLAUDE.md) (contributor guide)

---

## Project layout

```text
Job-Radar/
├── backend/
│   ├── app/
│   │   ├── resume/        # the resume parser: text extraction, rules, Gemini reading, merge, form mapping
│   │   ├── jobs/          # job search: company directory, job-source connectors, careers-page detection
│   │   ├── ai/            # Gemini provider (returns None when no key or on failure)
│   │   ├── api/           # FastAPI routers: resume, profiles, companies, jobs
│   │   ├── db/            # SQLAlchemy models (profiles, settings, companies, job postings), engine/session
│   │   ├── utils/         # date parsing
│   │   ├── config.py      # paths, env vars, .env loading
│   │   ├── schemas.py     # profile facts and preferences
│   │   └── main.py        # FastAPI app (also serves the built UI)
│   ├── tests/             # pytest: parser accuracy (14 sample resumes), form mapping, job sources, API
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/              # React 19 + TypeScript + Vite + Tailwind: Welcome, Profile form, Find Jobs
├── docs/                  # RESUME_PARSER, JOB_SEARCH, PROFILE_FIELDS_SPEC, DESIGN
├── scripts/               # setup.bat, start_job_radar.bat / .ps1
├── data/                  # runtime only (git-ignored): job_radar.db
├── .env.example           # copy to .env for GEMINI_API_KEY (and optional job-board keys)
└── pytest.ini
```

---

## Prerequisites

- **Python 3.12 or newer**
- **Node.js 18 or newer, with npm**
- *(Optional)* a **Gemini API key** from https://aistudio.google.com/apikey

## Setup (Windows)

Run `scripts\setup.bat` once, or by hand from the project root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

> PowerShell 5.1 has no `&&` (use `;`), and if it blocks `npm`, use `npm.cmd`.

## Running

```powershell
scripts\start_job_radar.bat          # add --no-browser to skip opening the browser
```

Open **http://127.0.0.1:8000**. API docs: **http://127.0.0.1:8000/docs**.

Development mode (hot reload):

```powershell
# terminal 1
$env:PYTHONPATH = "backend"; .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# terminal 2 (Vite proxies /api to :8000)
npm.cmd --prefix frontend run dev    # http://localhost:5173
```

## Using it

1. **Welcome page**: choose *Fill with your resume* (upload or drag a file) or *Fill manually*.
2. **Profile form**: review the filled fields. Fields marked **Check** were harder to read. Category
   and the other eligibility details are always yours to choose; if your resume states a category,
   it is offered as a suggestion.
3. **Save profile**: required fields are checked first; the saved form reloads next time you open
   *My Profile*.

## Configuration

| Setting | Where | Default |
|---|---|---|
| Gemini API key | `GEMINI_API_KEY` in `.env` (copy `.env.example`) | none (built-in parser only) |
| Gemini model | `GEMINI_MODEL` in `.env` | `gemini-3.1-flash-lite` (free tier) |
| Data folder | `JOB_RADAR_DATA_DIR` | `./data` |
| Database | `JOB_RADAR_DB_PATH` / `JOB_RADAR_DATABASE_URL` | `<data>/job_radar.db` |

The key is a server setting for developers: users never see it, and no page or API endpoint shows
or changes it. `.env` and `data/` are git-ignored.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q                    # backend: 21 tests, offline, ~5 s
npm.cmd --prefix frontend run build                      # frontend type check + build
cd backend; ..\.venv\Scripts\python.exe -m tests.resume_eval   # per-field accuracy report
```

Tests never use a Gemini key or the network.
