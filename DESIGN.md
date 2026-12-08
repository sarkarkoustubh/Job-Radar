# Job Radar: Design

This document covers the UI and UX design of the Job Radar web app: principles, visual language (tokens), components, screen layouts and interaction patterns. It describes the current implementation in `frontend/src/` and is the reference for any new UI work. System internals are in [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 1. Design principles

1. **Evidence over assertion.** Every verdict sits next to its proof: the requirement, the candidate's value and a verbatim quote from the official ad. Official links and the cached PDF are always one click away.
2. **Honest uncertainty.** There are three verdict states, not two. "Needs Check" (amber) is a first-class outcome. Failures are shown, never hidden.
3. **Calm and scannable.** A neutral slate palette, white cards and one accent colour (indigo). Colour carries meaning (verdict, urgency, status) and is not decoration.
4. **AI is clearly labelled.** AI-generated content sits in a distinct indigo-tinted card with an explicit amber "AI-generated … verify below" label, apart from official text.
5. **Trust through transparency.** The Coverage Proof page and the state audit trail make the system's completeness claim something the user can inspect.
6. **Works without AI.** The UI degrades gracefully: the "Rule Mode" pill links to Settings, and empty AI sections explain how to enable them.

---

## 2. Visual language

### 2.1 Colour

Tailwind default palette plus a few custom tokens (`tailwind.config.js`, `index.css`).

| Role | Token / class | Usage |
|---|---|---|
| App background | `#F8FAFC` (`slate-50`) | `body`, page canvas |
| Surface | `surface` `#FFFFFF`, `surface.muted` `#F8FAFC`, `surface.subtle` `#F1F5F9` | Cards, inset panels |
| Text | `slate-900` primary · `slate-600/700` body · `slate-500` secondary · `slate-400` captions and icons | |
| Borders | `slate-200` (cards use `slate-200/90`) | |
| Primary action | `slate-900` (hover `slate-800`) | `.btn-primary`, active nav item, logo tile |
| Accent | `indigo-600` (hover `indigo-700`), tints `indigo-50/200` | `.btn-accent`, focus rings, AI surfaces, links |
| Success / Eligible / Complete | `emerald-50` bg · `emerald-200` border · `emerald-600/800` icon and text | |
| Warning / Needs Check / Rule Mode / deadline soon | `amber-50` · `amber-200/300` · `amber-600/800/900` | |
| Danger / Not Eligible / Failed / Incomplete / urgent | `rose-50` · `rose-200` · `rose-600/700/800` | |
| Running / Pending | `indigo-50` · `indigo-200` · pulsing `indigo-500` dot | |

Semantic colours always pair a tinted background, a stronger border and dark text, plus an icon, so status never relies on colour alone.

### 2.2 Typography

- Font: **Inter**, falling back to the system UI stack (`ui-sans-serif, system-ui, Segoe UI, Roboto…`). Inter character variants `cv02 cv03 cv04 cv11` are enabled.
- Scale in use:
  - Page title: `text-2xl font-semibold tracking-tight`
  - Section heading: `text-base font-semibold`
  - Card title: `text-[16px] font-semibold`
  - Body: `text-sm`
  - Metadata and chips: `text-xs`
  - Micro-labels: `text-[10px]`–`text-[11px]` `uppercase tracking-wider font-semibold text-slate-400`
- Monospace (`font-mono`) for machine states such as `State: EVALUATED`.

### 2.3 Shape, elevation and spacing

- Radius: `rounded-lg` for controls and chips, `rounded-xl` for cards (`.card`), `rounded-2xl` for hero sections and modals, `rounded-full` for badges and pills.
- Shadows (custom): `shadow-card` = `0 1px 2px rgba(15,23,42,.04)`; `shadow-card-hover` = `0 4px 12px -2px rgba(15,23,42,.08)`.
- Content width `max-w-6xl`, gutters `px-4 sm:px-6`, page padding `py-6 sm:py-8`, vertical rhythm `space-y-5`/`space-y-6`; card padding `p-5`.
- Icons: **lucide-react**, `h-4 w-4` inline, `h-3.5 w-3.5` in chips, `h-5 w-5` in the logo.

### 2.4 Shared CSS component classes (`src/index.css`)

| Class | Look |
|---|---|
| `.card` | White, `border-slate-200/90`, `rounded-xl`, `shadow-card` |
| `.btn-primary` | Slate-900 filled, white text; the main action |
| `.btn-accent` | Indigo filled; key positive action (e.g. *Official Advertisement PDF*) |
| `.btn-secondary` | White, bordered; secondary actions |
| `.btn-ghost` | Text-only, slate hover background |
| `.input-field` | Full width, bordered, `rounded-lg`, indigo focus border with `ring-indigo-500/15` |
| `.label-text` | `text-xs font-medium text-slate-600` above inputs |

All buttons share `inline-flex items-center gap-2`, a visible focus ring, and `disabled:opacity-50 cursor-not-allowed`.

---

## 3. Information architecture

```
Header (sticky)  ─ Logo "Job Radar · Verified Official Tracker"
                 ─ Nav: Jobs · Run Scan · Coverage Proof · Profile · Websites · Settings
                 ─ Status pill: API Offline | Gemini AI Ready | Rule Mode → /settings
Main (max-w-6xl)
  /              Jobs (Verified Opportunities)
  /jobs/:id      Job Detail
  /scan          Run Scan
  /coverage      Coverage Proof & Audit Ledger
  /profile       Eligibility Profiles
  /websites      Monitored Websites & Sources
  /settings      Settings
  *              → redirect to /
```

On desktop (`md` and up) the nav is inline in the header; below `md` it moves to a horizontally scrolling chip row under the logo. The active item is a filled slate-900 pill.

---

## 4. Core components

| Component | Purpose & anatomy |
|---|---|
| **Layout** | Sticky translucent header (`bg-white/95 backdrop-blur`), nav, health/AI status pill, centred main column. |
| **VerdictBadge** | Pill: ✓ *Eligible* (emerald) · ? *Needs Check* (amber) · ✕ *Not Eligible* (rose). Sizes `sm`/`md`. |
| **RunStatusBadge** | COMPLETE (emerald, shield-check) · RUNNING/PENDING (indigo, pulsing dot) · INCOMPLETE (rose, shield-alert) · FAILED (rose, triangle). |
| **AdStateBadge** | Small square badge: EVALUATED (emerald), FAILED (rose), any intermediate state (slate). |
| **JobCard** | The whole card is a link. Top row: title (truncate, indigo on hover), Saved/Applied chip, organisation with building icon, verdict badge and chevron. Metadata strip: pay level (₹ icon, "Pay level in PDF" if missing), deadline chip coloured by urgency (`urgent` rose, `soon` amber, `closed` struck-through slate, otherwise neutral) with exact date, "Opens …", and a sources chip ("FreeJobAlert +2", with the full list in a tooltip). |
| **MatchChecklist** | Divided list; each row has a status circle (✓/✕/?), the criterion label, a *Match / Mismatch / Verify* pill, a two-column "Ad Requirement" vs "Your Profile Value" panel, and a quote block (indigo left border, italic, quote icon). |
| **KeyFactsGrid** | Grid of label/value tiles: Pay Scale / Pay Level, Application Starting Date, Application Last Date, Total Vacancies (with category breakdown chips), Age Limit, Application Fee, Selection Process, Job Location. |
| **FilterDrawer** | Expandable inline card above the job list (not an overlay). Fields: source website, qualifications, subjects, marks %, exams, Ph.D., max experience, age, category/PwBD, job types, states, minimum pay level, keywords. Actions: *Apply & Re-evaluate* (uses `evaluate-preview`; shows "Evaluating..." while running) and *Reset* (back to the profile's values). |
| **CoverageTable** | Per website: status, pages walked, boundary proof (stop reason and oldest date), discovered, evaluated, pending/failed, coverage %. |
| **StateAuditTrail** | Card with the current state in monospace and a vertical timeline of transitions (time, note, evidence). A FAILED run is called out: "Pipeline stopped at FAILED: …". |
| **AddWebsiteModal** | Centred modal (`max-w-2xl`, `rounded-2xl`, blurred slate backdrop). Fields: name, base/listing URL, item, title, link, date selectors, date format (strftime), next-page selector, page URL template. *Test Preview* shows the parsed items and errors before *Save*. |
| **EmptyState** | Icon, title, description and an optional action, for empty lists and first-run screens. |

---

## 5. Screens

### 5.1 Jobs: "Verified Opportunities" (`/`)

```
┌ Verified Opportunities ────────────────────── [Mode: CV Only|Manual|Hybrid] [Profile ▾] [Filters] ┐
│ Every official advertisement read and verified against your criteria…                            │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [🔍 Search title, org, advt...]                                                                   │
│ ( Eligible 12 ) ( Needs Check 8 ) ( All Scanned 143 ) ( Saved / Applied 3 )   ⚠ 4 failed ads     │
│ [Filter drawer: inline card, when open]                                                            │
│ ┌ JobCard ────────────────────────────────────────────────┐                                       │
│ │ Assistant Professor (Mathematics)      [✓ Eligible]  ›  │                                       │
│ │ 🏢 NIT Example                                            │                                       │
│ │ ₹ Level 10  ⏰ 6d left (21 Dec 2026)  Opens 1 Dec  🌐 CU-Chayan +1                            │
│ └─────────────────────────────────────────────────────────┘                                       │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- The default tab is **Eligible**. Search is debounced by 250 ms.
- Changing the mode or profile re-fetches immediately. The mode and profile are saved in `localStorage`.
- Filters start from the active profile. Once edited, they stay "dirty" until reset, and results are computed through the preview endpoint.
- Offline, loading and error states use `EmptyState` or inline alerts.

### 5.2 Job Detail (`/jobs/:id`)

Sections, top to bottom:

1. **Header**: "Back to Jobs List" link, post title, organisation, verdict (`md`), verdict summary, and tracker toggles *Save Job ↔ Saved* (filled bookmark) and *Mark Applied ↔ Applied*, with a "Saved to tracker" toast.
2. **AI Role Overview**: indigo gradient hero card with a sparkle icon tile and an amber label: *"AI-generated quick role guide — not written in official ad; verify below"*. Contains the summary, a "Typical Day-to-Day Duties" list and a "Career Growth Path" panel. When empty, it explains how to add a Gemini key.
3. **Key Facts**: `KeyFactsGrid`.
4. **Official Documents & Verified Links**: buttons in priority order: *Official Advertisement PDF* (accent), *Open Cached Local PDF Copy* (emerald secondary), *Official Website Page*, *Apply Online Link* (primary). Then "Discovered On Source Website(s)" chips, each with its listed date.
5. **Eligibility**, a 12-column grid: *Your Eligibility Match Proof* (`MatchChecklist`, 7 columns) next to a 5-column side rail with *Official Eligibility Text (from Ad)* (scrollable, `max-h-80`, pre-wrap) and *Personal Notes* (textarea and Save Note).
6. **State Audit Trail**.

### 5.3 Run Scan (`/scan`)

- **Run Date-Range Scan** card: From Date and To Date inputs, a website checklist (enabled sources preselected), and a Start button. The subtitle reads: "Walk every listing in your date window to official PDFs with mathematical completeness".
- **Upload Employment News / Official PDF**: a drag-and-drop zone that highlights on drag-over, plus a file picker. A success message names the new scan number.
- **Scan #N Live Progress**: polls every 2 s while the run is PENDING or RUNNING. Shows the run status badge, per-source rows, and a *Retry failed* action when the run is done.
- **Recent Scan Runs** list.

### 5.4 Coverage Proof & Audit Ledger (`/coverage`)

- Run selector, and a run header "Scan #N: COMPLETE/INCOMPLETE" with the error summary.
- **Per-Website Completeness Proof**: `CoverageTable`.
- **All Scanned Ads Ledger (n)**: columns *Advertisement · Sources · Links / Posts · Extraction / Failure Reason* with an `AdStateBadge` on each row, and a "Filter ledger..." search box. *Retry failed* button.

### 5.5 Eligibility Profiles (`/profile`)

- Profile selector, *New Profile*, Profile Name, Match mode.
- **Upload Your CV** (PDF, DOCX or TXT): the extracted values fill the form for review.
- **Who I Am (Decides Eligibility)**: highest degree, all degrees, subjects/disciplines, marks %, qualifying exams cleared, Ph.D., relevant experience, date of birth (optional), current age, category (government relaxation), PwBD, skills/tools.
- **What I Want (Preference Filters)**: preferred job types, preferred states/cities, minimum pay level (7th CPC), focus keywords.
- Comma-separated text inputs are used for list fields.

### 5.6 Monitored Websites & Sources (`/websites`)

One card or row per source: name, category, base URL, notes, last status and health alert. An accessible toggle switch (`role="switch"`, `aria-checked`, indigo when on) enables or disables it. A disabled source is dimmed (`opacity-65`, muted background). *Add New Website* opens `AddWebsiteModal`.

### 5.7 Settings (`/settings`)

- **Gemini AI Configuration**: API key (shown masked once set, with a "set" indicator) and model.
- **PDF Watch Folder**: local folder path.
- **Auto-Scan Schedule**: frequency (Manual Only (Off) / Daily / Weekly), run time (24h), day of week (weekly only), and look-back window in days.
- Save gives inline success or error feedback.

---

## 6. Interaction and content patterns

- **Status vocabulary** is the same everywhere:
  - Verdicts: Eligible / Needs Check / Not Eligible
  - Criterion results: Match / Mismatch / Verify
  - Run status: COMPLETE / INCOMPLETE / RUNNING / PENDING
  - Ad states: shown in the backend enum's uppercase form
- **Dates** use the `en-IN` format "21 Dec 2026". Deadline chips read "Closed Nd ago", "Closes today", "Closes tomorrow", "Closes in N days" or "Last date not listed". Their tone is *urgent* (rose) for 5 days or fewer, *soon* (amber) for 14 days or fewer, then *open*. Non-ISO official date strings are shown verbatim.
- **External links** open in a new tab (`target="_blank" rel="noreferrer"`) and carry an external-link icon.
- **Loading**: spinners on the triggering button (disabled while busy); live polling for runs.
- **Errors**: inline rose alerts with the API message. A global "API Offline" pill appears when `/api/health` fails.
- **Copy tone**: plain English, short, and explicit about provenance ("from Ad", "AI-generated", "Verified").

## 7. Accessibility

- Semantic landmarks (`header`, `nav` with `aria-label`, `main`); headings in order.
- Status is never shown by colour alone: there is always an icon and a text label.
- Focus rings on all interactive controls (`focus:ring-2`); the job card link has its own focus ring.
- Toggles expose `role="switch"` and `aria-checked`.
- Things to improve: modal focus trap and Escape-to-close; `aria-live` for scan progress; contrast check of `text-slate-400` micro-labels (below 4.5:1 on white for small text).

## 8. Guidelines for new UI

- Reuse `.card`, the `.btn-*` classes, `.input-field` and `.label-text`. Do not add new colours or one-off shadows.
- Use the semantic colour mapping in §2.1. Indigo is for accent and AI, never for status.
- Keep AI-generated content visually separate and labelled.
- Any new status must have an icon, a text label and a colour.
- Mirror new API fields in `src/types/api.ts` and call them through `src/api/client.ts`.
- Check every new screen at the mobile breakpoint (below `md`).
