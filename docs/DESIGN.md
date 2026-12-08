# Job Radar: Design

This document covers the UI and UX design of the Job Radar web app: principles, visual language (tokens) and screens. It describes the current implementation in `frontend/src/` and is the reference for new UI work. The parser internals are in [RESUME_PARSER.md](RESUME_PARSER.md).

---

## 1. Design principles

1. **The user stays in control.** Anything read from a resume is a suggestion in an editable field. Values that were hard to read carry an amber **Check** marker, which clears once the user edits the field.
2. **Never guess sensitive facts.** Category, PwD, ex-serviceman and similar fields are always chosen by the user. A value stated in the resume is offered as a one-click suggestion only.
3. **Calm and scannable.** A neutral slate palette, white cards and one accent colour (indigo). Colour carries meaning (amber = check, rose = error, emerald = saved) and is not decoration.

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
| Success / Saved | `emerald-50` bg · `emerald-200` border · `emerald-600/800` icon and text | |
| Warning / Check this field | `amber-50` · `amber-200/300` · `amber-600/800/900` | |
| Danger / Errors / Missing required fields | `rose-50` · `rose-200` · `rose-600/700/800` | |
| Filled from resume | `indigo-50` · `indigo-200` · `indigo-600/900` | |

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

## 3. Screens

```
  /           Welcome: two options, "Fill with your resume" (upload, drag and drop) and "Fill manually"
  /profile    Profile form: 6 numbered sections, sticky Save bar, review banners
```

- **Welcome**: two equal cards. Upload shows a spinner and "Reading <file>…" while parsing; errors (too large, old .doc, unreadable) appear in a rose alert below the cards.
- **Profile form**: sections follow docs/PROFILE_FIELDS_SPEC.md (personal, education, experience, eligibility, languages and skills, exams and additional). Education and experience are repeatable cards with Add/Remove. After a resume upload, an indigo banner says how many fields were filled and an amber banner lists parser warnings. Save validates the required fields and lists what is missing in a rose box at the top.

## 4. Accessibility

- Semantic landmarks (`header`, `nav` with `aria-label`, `main`); headings in order.
- Status is never shown by colour alone: there is always an icon and a text label.
- Focus rings on all interactive controls (`focus:ring-2`); the upload card works with Enter/Space as well as click and drag-and-drop.
- Every input sits inside a `<label>`; required fields show a red `*`.
- Things to improve: `aria-live` for the parsing status; contrast check of `text-slate-400` hints (below 4.5:1 on white for small text).

## 5. Guidelines for new UI

- Reuse `.card`, the `.btn-*` classes, `.input-field` and `.label-text`. Do not add new colours or one-off shadows.
- Use the semantic colour mapping in §2.1. Indigo is for accent and AI, never for status.
- Values filled from a resume stay editable; mark uncertain ones with the **Check** marker (`VerifyMark` in `components/form/fields.tsx`).
- Any new status must have an icon, a text label and a colour.
- Mirror new API fields in `src/types/api.ts` and call them through `src/api/client.ts`.
- Check every new screen at the mobile breakpoint (below `md`).
