# Resume parser

How an uploaded resume becomes the pre-filled profile form. The form fields are defined in
[PROFILE_FIELDS_SPEC.md](PROFILE_FIELDS_SPEC.md).

## Flow

```
upload (PDF / DOCX / TXT / image, max 10 MB)
  │
  ▼
text.py ─────────── extract text: PDF reading order (two columns, tables), DOCX body + tables +
  │                 text boxes + headers; flags scanned PDFs (< 60 characters per page)
  ├──► rules.py ──── rule-based parser (always runs, offline):
  │                   sections.py  find headings (Education, Experience, Skills, ... in many wordings)
  │                   personal.py  name, email, phone, DOB, gender, city/state, category, PwD
  │                   education.py 10th → PhD: degree, field, institute, board/university, years, marks/CGPA
  │                   experience.py title, organisation, dates, current job, total years
  │                   lists.py     exams, certifications, skills, languages (+ proficiency),
  │                                publications, awards, affiliations, patents
  ├──► ai.py ─────── Gemini (only when a key is set): reads the PDF/image itself plus the text layer
  ▼
merge.py ────────── AI values first; name/email/phone/institute are checked against the resume
  │                 text (an invented value is dropped); rule results fill every gap
  ▼
form.py ─────────── map onto the form: dropdown values (degree, stream, institute category,
  │                 sector, employment type), 10-digit phone, durations, computed fields,
  │                 per-field confidence, "check" list, missing required fields, warnings
  ▼
ResumeParseResult { fill: { form, confidence, needsVerification, missingRequired,
                            suggestions, warnings }, method, is_scanned, ... }
```

Rules the form layer follows:

- **Manual-only fields are never filled** (category, PwD, ex-serviceman, widow, government
  servant). If the resume states a category it is returned in `suggestions`, and the UI offers it
  as a one-click choice.
- **Confidence**: `high` for name, email, phone, degree, institute, years, job title, organisation
  and dates; `medium` for DOB, gender, city, marks, stream "Other", sector, specialization,
  languages and lists; `low` for a guessed "Full-time". Everything not `high` is in
  `needsVerification`, and the UI shows a **Check** marker on it.
- **Warnings** follow the spec's error table: phone not 10 digits, age outside 18–70, future dates,
  end before start, more than 50 years of experience, education out of order, job before the first
  degree, more than 5 education entries or more than 20 skills.

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/resume/parse` | multipart `file` → `ResumeParseResult`. Stores nothing. 400 for empty, old `.doc` or unreadable files; 413 over 10 MB. |
| `GET` | `/api/resume/options` | Dropdown values (degrees, streams, institute categories, sectors, employment types, ...). |
| `PUT` | `/api/resume/profiles/{id}/form` | Save the reviewed form (camelCase JSON). Also stores the derived facts (`who_i_am`). |
| `GET` | `/api/resume/profiles/{id}/form` | The last saved form, or `null`. |

The saved form lives in `profiles.who_i_am_json` under `details`, so no database migration is needed.

## Gemini (optional)

Without a key the rule-based parser does everything. A developer can set `GEMINI_API_KEY` in the
git-ignored `.env` to add AI reading, which is needed for scanned resumes and photos. Users never see
the key or any mention of AI. Every AI
call goes through `app/ai/provider.py`, which returns `None` on any failure, and the parser then falls back to
the rules.

### Staying on the free tier

- The default model is `gemini-3.1-flash-lite`, listed as "Free of charge" on the
  [pricing page](https://ai.google.dev/gemini-api/docs/pricing). Only switch `GEMINI_MODEL` to another
  model marked free there.
- The cost depends on the key's Google project, not on the model alone. A key stays free as long as no
  billing account is linked to its project. With no billing account, going over the free limits only
  makes requests fail, and the parser falls back to the rules. You are never charged.
- On the free tier, Google may use the prompts (the resume text) to improve its products. For real users'
  resumes, consider this before turning the key on.

## Accuracy

`backend/tests/resume_samples.py` holds 14 resumes from different fields (teaching, software,
nursing, law, accounting, PhD research, diploma/ITI, MBA, a student, medicine, design, pharmacy, a
US-style resume) and layouts (PDF, two-column PDF, DOCX with tables, DOCX layout tables, TXT/Markdown).

```powershell
cd backend
$env:GEMINI_API_KEY = ""; ..\.venv\Scripts\python.exe -m tests.resume_eval   # rules only
..\.venv\Scripts\python.exe -m tests.resume_eval <your-key>                   # with Gemini
```

The rule-based parser fills **100% (654/654)** of the checked fields correctly. The test
`test_rule_parser_accuracy_on_sample_resumes` requires at least 95% overall and 85% per resume.
These samples were written for development, so add real (anonymised) resumes to the set to measure
accuracy on real-world layouts.
