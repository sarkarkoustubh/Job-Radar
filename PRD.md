# Job Radar: Product Requirements Document

| | |
|---|---|
| **Product** | Job Radar: verified official recruitment tracker |
| **Version** | 1.0 (as built) |
| **Status** | Working local release; all 16 backend tests passing |
| **Last updated** | 2026-12-08 |
| **Related** | [REQUIREMENTS.md](REQUIREMENTS.md) (detailed requirements) · [ARCHITECTURE.md](ARCHITECTURE.md) · [DESIGN.md](DESIGN.md) |

---

## 1. Problem

Indian government, university, PSU and research-institute jobs are announced in thousands of official PDFs every month. These appear in Employment News, on CU-Chayan, on institute websites, and are re-posted by aggregator sites such as FreeJobAlert and SarkariResult. A candidate looking for jobs they can actually apply to faces four problems:

1. **Volume and fragmentation.** The same ad appears on several sites, in different forms, often without the eligibility details.
2. **Aggregators are not authoritative.** Their summaries drop or misstate criteria. The truth is in the official notification PDF.
3. **Eligibility is complex.** Degree and subject equivalence, minimum marks, NET/GATE/SET, Ph.D. or NET exemption, essential versus desirable experience, category age relaxation, vacancies per category, and deadlines. Working this out by hand for every post is slow and error-prone.
4. **No assurance of coverage.** With any scraper or job board, the candidate cannot tell whether an ad was missed. A silent miss can cost a career opportunity.

## 2. Vision

> *"Tell me every official job published between these two dates that I am eligible for, show me the exact line in the official PDF that proves it, and prove that nothing was skipped."*

Job Radar is a personal, local-first tool that reads every advertisement in a date range, goes to the official source, extracts each post, checks it against the candidate's profile with quoted evidence, and publishes an auditable completeness ledger.

## 3. Target users

| Persona | Description | Primary need |
|---|---|---|
| **Fresh post-graduate** (default persona: M.Sc. Mathematics, NET/GATE qualified, UR, about 25) | Applying for Assistant Professor, JRF/SRF, Project Associate, lecturer and technical posts | Find eligible academic and research posts fast; never miss a deadline |
| **Government job aspirant** | Graduate targeting central/state government, PSU and bank posts | Filter a large volume down to posts where they meet the age, category and qualification rules |
| **Experienced academic** | Ph.D. holder with experience, moving between institutions | Senior faculty posts whose Ph.D. or experience rules they meet |
| **Power user / maintainer** | Technically able user who adds new websites | Add a source without writing code and check that it is crawled completely |

It is single-user and runs on the candidate's own Windows PC. There are no accounts and no hosting.

## 4. Goals and non-goals

### Goals

- **G1. Completeness you can verify.** For every scan, show for each website that the date boundary was reached with no page gaps, and that every discovered ad ended `EVALUATED` or `FAILED` with a reason.
- **G2. Official evidence only.** Verdicts come from the official notification. Every criterion carries a verbatim quote from the ad.
- **G3. Eligibility that is honest about uncertainty.** Three verdicts: Eligible, Needs Check (ambiguous) and Not Eligible (a definite mismatch). Infrastructure errors are never shown as "Not Eligible".
- **G4. Low-effort profile setup.** Upload a CV, enter facts by hand, or combine the two.
- **G5. Works offline and free.** The full workflow runs without an AI key. Gemini only improves quality.
- **G6. Extensible sources.** Add websites from the UI with CSS selectors and a live preview.

### Non-goals (v1)

- Multi-user accounts, cloud hosting or mobile apps.
- Applying on the user's behalf, filling forms or paying fees.
- Bypassing CAPTCHAs, logins, paywalls or anti-bot protection.
- Private-sector job boards (Naukri, LinkedIn and similar are blocked as "official" sources).
- Push notifications by e-mail or SMS.
- Guaranteeing correctness of extracted facts. The product shows evidence so the user can verify it.

## 5. Success metrics

| Metric | Target |
|---|---|
| Ads silently dropped (discovered ≠ evaluated + failed) | **0**, enforced by the auditor |
| Runs marked COMPLETE while a source had gaps, errors or failed ads | **0** |
| Criterion checks with an evidence quote (when the ad text contains one) | ≥ 90 % |
| Verdicts later found to be false "Eligible" by the user | Minimise; ambiguous cases go to Needs Check |
| Time from "Start scan" to the first eligible job in the UI (one week, 7 sources) | Minutes, not hours |
| Setup time for a new user with a CV | < 5 minutes |

## 6. User journeys

1. **First run.** The user starts the app with the launcher. A default profile and 8 sources are already seeded. They open **Profile**, upload a CV, check the values found, and choose Hybrid mode.
2. **Weekly scan.** On **Run Scan** they pick the last 7 days, keep all websites selected and start. A live panel shows per-source progress. When it finishes, the run is COMPLETE or INCOMPLETE with reasons.
3. **Review.** The **Jobs** page opens on the *Eligible* tab. Each card shows title, organisation, pay level, days left and sources. Clicking a card opens the detail page: AI role overview, key facts, the official PDF and the cached copy, the apply link, the match checklist with quotes, and the audit trail. The user saves the job or marks it applied and adds notes.
4. **What-if filtering.** In the filter drawer they try different values, for example "with a Ph.D." or "OBC category", and re-evaluate all jobs instantly without changing the saved profile.
5. **Trust check.** **Coverage Proof** shows each website's boundary proof, pages walked and coverage %, and a ledger of every ad with its state or failure reason. They press **Retry failed** once a site is back up.
6. **Employment News.** They download the weekly e-paper PDF into the watch folder, or upload it on Run Scan. It is split into advertisements and processed. Image-only pages need a Gemini key for OCR.
7. **New source.** On **Websites → Add New Website** they enter a listing URL and CSS selectors, press **Test Preview** to see the parsed items, then save. The site is included in later scans.
8. **Set and forget.** In **Settings** they enable a daily scan at 08:00 with a 2-day look-back.

## 7. Features (scope v1)

| # | Feature | Priority | Status |
|---|---|---|---|
| F1 | Date-range scan across selected sources, with live progress | P0 | Built |
| F2 | Per-ad state machine with audit trail and failure reasons | P0 | Built |
| F3 | Completeness audit: boundary proof, page gaps, exact accounting, coverage % | P0 | Built |
| F4 | Official link resolver (official-domain allow-list, aggregator block-list, one-hop PDF follow) | P0 | Built |
| F5 | PDF and HTML text extraction; scanned-PDF detection; Gemini Vision OCR | P0 | Built |
| F6 | Multi-post extraction with verbatim evidence quotes (Gemini + rule-based fallback) | P0 | Built |
| F7 | Eligibility engine: 8 eligibility rules, 4 preference rules, 3 modes, 3 verdicts | P0 | Built |
| F8 | Profiles: CV upload (PDF/DOCX/TXT), manual Who I Am / What I Want | P0 | Built |
| F9 | Jobs list with tabs, search, source filter and what-if filter drawer | P0 | Built |
| F10 | Job detail page with evidence, links, cached PDF and audit trail | P0 | Built |
| F11 | Cross-site de-duplication (SHA-256, org + advt no) keeping every sighting | P1 | Built |
| F12 | 7 built-in sources + PDF watch folder + PDF upload | P1 | Built (Employment News web is blocked by its expired TLS certificate) |
| F13 | Add custom websites with CSS selectors and live Test Preview | P1 | Built (AJAX "load more" not yet implemented) |
| F14 | Tracker: saved / applied / dismissed + notes | P1 | Built |
| F15 | AI role overview (duties, career path), clearly labelled | P2 | Built |
| F16 | Daily/weekly auto-scan scheduler | P2 | Built |
| F17 | Scraper health alerts (drop-to-zero against baseline) | P2 | Built |
| F18 | Retry failed ads | P1 | Built |

## 8. Constraints and assumptions

- Runs on Windows 10/11, Python 3.12+ and Node 18+, on a personal machine. The default watch folder is `d:\Downloads`.
- Source websites change without notice. Health alerts and INCOMPLETE status make breakage visible rather than silent.
- Some official sites block automated access or have broken TLS. These cases are reported, never worked around.
- The Gemini free tier may rate-limit. Every AI call falls back to rules.
- Eligibility rules follow common Government of India conventions (age relaxation OBC +3, SC/ST +5, PwBD +10). Individual ads may differ, which is why every check shows its evidence.

## 9. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Site layout changes break a connector | Missed ads | INCOMPLETE status, health alerts, re-list verification, per-site tests |
| Wrong extraction (dates, degrees) | False verdicts | Verbatim quotes, Needs Check for ambiguity, official text shown alongside |
| LLM invents facts | False "Eligible" | Quotes re-anchored to the source text; temperature 0; rule-based cross-checks |
| Legal or ToS issues from crawling | Blocking or complaints | robots.txt, throttling, exact domain allow-lists, no bypassing, personal use only |
| API key leakage | Misuse of the key | Local-only binding; masked in the API. *Open:* encrypt at rest |

## 10. Future directions (post-v1)

- Desktop notifications or an e-mail digest when new Eligible jobs arrive or a deadline is within 3 days.
- AJAX "load more" pagination for custom websites.
- Calendar export (.ics) of application deadlines.
- Per-profile tracking, and export to CSV.
- Database migrations (Alembic) and encrypted storage of secrets.
- More Tier-1 sources (state PSCs, CSIR labs, IIT/NIT career pages).
