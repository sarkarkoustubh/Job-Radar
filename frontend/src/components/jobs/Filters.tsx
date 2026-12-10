import { useEffect, useState } from 'react'
import { Search, SlidersHorizontal, X } from 'lucide-react'
import type { JobFacets, SortOrder } from '../../types/api'

export interface JobFilters {
  remoteOnly: boolean
  includeJobBoards: boolean
  jobTypes: string[]
  experience: string[]
  /** The time range: jobs posted in the last N days (null: any time). */
  postedWithinDays: number | null
  salaryOnly: boolean
  industries: string[]
  onlyCompanyIds: number[]
  minMatch: number | null
  sort: SortOrder
  /** Search every job site, not only the chosen ones (the source chooser decides instead). */
  allSites: boolean
  /** verified: only jobs confirmed on the organisation's own website. */
  verification: 'all' | 'verified'
  eligibility: 'eligible' | 'possible' | null
  /** Drop the jobs whose rules the profile does not meet. */
  hideNotEligible: boolean
  /** Only these places (the first part of each job's location). */
  locations: string[]
  /** Only jobs whose last date to apply is within this many days. */
  closingWithinDays: number | null
  postedFrom: string | null
  postedTo: string | null
}

export const DEFAULT_FILTERS: JobFilters = {
  remoteOnly: false,
  includeJobBoards: true,
  jobTypes: [],
  experience: [],
  postedWithinDays: null,
  salaryOnly: false,
  industries: [],
  onlyCompanyIds: [],
  minMatch: null,
  sort: 'match',
  allSites: false,
  verification: 'verified',
  eligibility: null,
  hideNotEligible: false,
  locations: [],
  closingWithinDays: null,
  postedFrom: null,
  postedTo: null,
}

const JOB_TYPE_LABELS: Record<string, string> = {
  'full-time': 'Full-time',
  'part-time': 'Part-time',
  internship: 'Internship',
  contract: 'Contract',
  unspecified: 'Not stated',
}
const EXPERIENCE_LABELS: Record<string, string> = {
  '0-1': 'Fresher (0-1 yr)',
  '1-3': '1-3 years',
  '3-5': '3-5 years',
  '5-10': '5-10 years',
  '10+': '10+ years',
  unspecified: 'Not stated',
}
const EXPERIENCE_ORDER = ['0-1', '1-3', '3-5', '5-10', '10+', 'unspecified']
const JOB_TYPE_ORDER = ['full-time', 'internship', 'contract', 'part-time', 'unspecified']

export const MAX_DAYS = 180

export function daysLabel(days: number | null): string {
  if (!days) return 'Any time'
  if (days === 1) return 'Last 24 hours'
  return `Last ${days} days`
}

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value]
}

// --------------------------------------------------------------------------- applied filters as tags

export interface FilterChip {
  key: string
  category: string
  label: string
  /** The filters without this one. */
  remove: (f: JobFilters) => JobFilters
}

/** One tag per filter that narrows the results, with its category. */
export function filterChips(f: JobFilters, facets: JobFacets | null): FilterChip[] {
  const chips: FilterChip[] = []
  if (f.verification === 'verified')
    chips.push({ key: 'verification', category: 'Official advertisement', label: 'Confirmed only', remove: (x) => ({ ...x, verification: 'all' }) })
  if (f.eligibility)
    chips.push({
      key: 'eligibility',
      category: 'Eligibility',
      label: f.eligibility === 'eligible' ? 'Eligible by every rule' : 'Eligible or likely eligible',
      remove: (x) => ({ ...x, eligibility: null }),
    })
  if (f.hideNotEligible)
    chips.push({ key: 'hide-ne', category: 'Eligibility', label: 'Not eligible hidden', remove: (x) => ({ ...x, hideNotEligible: false }) })
  if (f.closingWithinDays)
    chips.push({
      key: 'closing',
      category: 'Apply by',
      label: `Within ${f.closingWithinDays} days`,
      remove: (x) => ({ ...x, closingWithinDays: null }),
    })
  for (const place of f.locations)
    chips.push({ key: `loc-${place}`, category: 'Location', label: place, remove: (x) => ({ ...x, locations: x.locations.filter((v) => v !== place) }) })
  if (f.postedWithinDays)
    chips.push({ key: 'days', category: 'Time range', label: daysLabel(f.postedWithinDays), remove: (x) => ({ ...x, postedWithinDays: null }) })
  if (f.postedFrom || f.postedTo)
    chips.push({
      key: 'dates',
      category: 'Posted',
      label: `${f.postedFrom ?? '…'} to ${f.postedTo ?? 'today'}`,
      remove: (x) => ({ ...x, postedFrom: null, postedTo: null }),
    })
  if (f.minMatch)
    chips.push({ key: 'match', category: 'Profile match', label: `${f.minMatch}% or more`, remove: (x) => ({ ...x, minMatch: null }) })
  for (const t of f.jobTypes)
    chips.push({ key: `type-${t}`, category: 'Job type', label: JOB_TYPE_LABELS[t] ?? t, remove: (x) => ({ ...x, jobTypes: x.jobTypes.filter((v) => v !== t) }) })
  for (const e of f.experience)
    chips.push({
      key: `exp-${e}`,
      category: 'Experience',
      label: EXPERIENCE_LABELS[e] ?? e,
      remove: (x) => ({ ...x, experience: x.experience.filter((v) => v !== e) }),
    })
  if (f.remoteOnly) chips.push({ key: 'remote', category: 'Work setup', label: 'Remote only', remove: (x) => ({ ...x, remoteOnly: false }) })
  if (f.salaryOnly) chips.push({ key: 'salary', category: 'Pay', label: 'Salary shown', remove: (x) => ({ ...x, salaryOnly: false }) })
  if (!f.includeJobBoards)
    chips.push({ key: 'boards', category: 'Job boards', label: 'Left out', remove: (x) => ({ ...x, includeJobBoards: true }) })
  for (const i of f.industries)
    chips.push({ key: `ind-${i}`, category: 'Industry', label: i, remove: (x) => ({ ...x, industries: x.industries.filter((v) => v !== i) }) })
  for (const id of f.onlyCompanyIds) {
    const name = facets?.companies.find((c) => (c.id ?? 0) === id)?.name ?? 'A company'
    chips.push({
      key: `co-${id}`,
      category: 'Company',
      label: name,
      remove: (x) => ({ ...x, onlyCompanyIds: x.onlyCompanyIds.filter((v) => v !== id) }),
    })
  }
  return chips
}

export function activeFilterCount(f: JobFilters): number {
  return filterChips(f, null).length
}

/** The box under the Filters button: every filter applied, as a removable tag with its category. */
export function AppliedFilters({
  filters,
  facets,
  onChange,
}: {
  filters: JobFilters
  facets: JobFacets | null
  onChange: (f: JobFilters) => void
}) {
  const chips = filterChips(filters, facets)
  return (
    <div className="flex min-h-[44px] flex-wrap items-center gap-2 rounded-xl border border-dashed border-slate-200 bg-white/70 px-3 py-2">
      {chips.length === 0 ? (
        <span className="text-xs text-slate-400">No filters applied: showing every job found.</span>
      ) : (
        <>
          {chips.map((c) => (
            <span
              key={c.key}
              className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-indigo-100 bg-indigo-50/70 py-1 pl-3 pr-1 text-xs text-indigo-900"
            >
              <span className="shrink-0 text-[10px] font-semibold uppercase tracking-wide opacity-40">{c.category}</span>
              <span className="truncate font-medium">{c.label}</span>
              <button
                type="button"
                className="rounded-full p-0.5 text-indigo-400 hover:bg-white hover:text-indigo-700"
                onClick={() => onChange(c.remove(filters))}
                aria-label={`Remove filter ${c.category}: ${c.label}`}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </span>
          ))}
          {chips.length > 1 && (
            <button
              type="button"
              className="ml-1 text-xs font-medium text-slate-500 hover:text-slate-800"
              onClick={() => onChange(chips.reduce((f, c) => c.remove(f), filters))}
            >
              Clear all
            </button>
          )}
        </>
      )}
    </div>
  )
}

// --------------------------------------------------------------------------- one-click filters above the results

/** The filters people use most, one click each, so the Filters window is rarely needed. */
export function QuickFilters({
  filters,
  profileReady,
  onChange,
}: {
  filters: JobFilters
  profileReady: boolean
  onChange: (f: JobFilters) => void
}) {
  const items: { key: string; label: string; on: boolean; toggle: () => JobFilters }[] = [
    ...(profileReady
      ? [
          {
            key: 'elig',
            label: 'Eligible for me',
            on: filters.eligibility === 'possible',
            toggle: () => ({ ...filters, eligibility: filters.eligibility === 'possible' ? null : ('possible' as const) }),
          },
          {
            key: 'hide',
            label: 'Hide not eligible',
            on: filters.hideNotEligible,
            toggle: () => ({ ...filters, hideNotEligible: !filters.hideNotEligible }),
          },
        ]
      : []),
    {
      key: 'soon',
      label: 'Closing in 7 days',
      on: filters.closingWithinDays === 7,
      toggle: () => ({ ...filters, closingWithinDays: filters.closingWithinDays === 7 ? null : 7 }),
    },
    { key: 'remote', label: 'Remote', on: filters.remoteOnly, toggle: () => ({ ...filters, remoteOnly: !filters.remoteOnly }) },
    { key: 'salary', label: 'Salary shown', on: filters.salaryOnly, toggle: () => ({ ...filters, salaryOnly: !filters.salaryOnly }) },
  ]
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Quick filters">
      <span className="text-xs font-medium text-slate-500">Quick filters</span>
      {items.map((i) => (
        <button
          key={i.key}
          type="button"
          aria-pressed={i.on}
          onClick={() => onChange(i.toggle())}
          className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
            i.on ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
          }`}
        >
          {i.label}
        </button>
      ))}
    </div>
  )
}

// --------------------------------------------------------------------------- the time-range slider

export function DaysSlider({ value, onChange, compact = false }: { value: number; onChange: (days: number) => void; compact?: boolean }) {
  const from = new Date(Date.now() - value * 86400000).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span className={`${compact ? 'text-lg' : 'text-2xl'} font-semibold tabular-nums text-slate-900`}>
          {value} <span className="text-sm font-normal text-slate-500">{value === 1 ? 'day' : 'days'}</span>
        </span>
        <span className="text-xs text-slate-500">
          {from} → today
        </span>
      </div>
      <input
        type="range"
        min={1}
        max={MAX_DAYS}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-2 w-full accent-indigo-600"
        aria-label="Jobs posted in the last how many days"
      />
      <div className={`mt-1 justify-between text-[11px] text-slate-400 ${compact ? 'hidden' : 'flex'}`}>
        <span>1 day ago</span>
        <span>{MAX_DAYS} days ago</span>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {[7, 15, 30, 60, 90].map((d) => (
          <button
            key={d}
            type="button"
            onClick={() => onChange(d)}
            className={`rounded-full border px-2.5 py-0.5 text-xs ${
              value === d ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-200 text-slate-600 hover:border-slate-300'
            }`}
          >
            {d} days
          </button>
        ))}
      </div>
    </div>
  )
}

// --------------------------------------------------------------------------- the filter window

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</legend>
      <div className="space-y-1.5">{children}</div>
    </fieldset>
  )
}

function ColumnTitle({ children }: { children: React.ReactNode }) {
  return <h3 className="border-b border-slate-100 pb-1.5 text-sm font-semibold text-slate-900">{children}</h3>
}

function Check({
  label,
  count,
  checked,
  onChange,
  type = 'checkbox',
}: {
  label: string
  count?: number
  checked: boolean
  onChange: () => void
  type?: 'checkbox' | 'radio'
}) {
  return (
    <label className="flex min-w-0 cursor-pointer items-center gap-2 rounded-md px-1 py-0.5 text-sm text-slate-700 hover:bg-slate-50 hover:text-slate-900">
      <input
        type={type}
        checked={checked}
        onChange={onChange}
        className={`h-4 w-4 shrink-0 border-slate-300 text-indigo-600 focus:ring-indigo-500 ${type === 'checkbox' ? 'rounded' : ''}`}
      />
      <span className="min-w-0 flex-1 truncate" title={label}>
        {label}
      </span>
      {count !== undefined && <span className="shrink-0 text-xs tabular-nums text-slate-400">{count}</span>}
    </label>
  )
}

/** One choice from a few, as a row of pills (takes one line instead of a list). */
function Pills<T>({ options, value, onChange }: { options: { value: T; label: string; count?: number }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5" role="radiogroup">
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(o.value)}
            className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors ${
              on ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-200 text-slate-700 hover:border-slate-300'
            }`}
          >
            {o.label}
            {o.count !== undefined && <span className={`tabular-nums ${on ? 'text-indigo-100' : 'text-slate-400'}`}>{o.count}</span>}
          </button>
        )
      })}
    </div>
  )
}

/** Several choices at once, as toggle pills. */
function Toggles({ options, selected, onToggle }: { options: { value: string; label: string; count?: number }[]; selected: string[]; onToggle: (v: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5" role="group">
      {options.map((o) => {
        const on = selected.includes(o.value)
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            onClick={() => onToggle(o.value)}
            className={`inline-flex max-w-full items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors ${
              on ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-200 text-slate-700 hover:border-slate-300'
            }`}
            title={o.label}
          >
            <span className="truncate">{o.label}</span>
            {o.count !== undefined && <span className={`tabular-nums ${on ? 'text-indigo-100' : 'text-slate-400'}`}>{o.count}</span>}
          </button>
        )
      })}
    </div>
  )
}

/** A long list (places, companies) in a fixed space: a small search, then the picked and the biggest few as pills. */
function ChipPicker({
  options,
  selected,
  onToggle,
  noun,
  top = 8,
}: {
  options: { value: string; label: string; count?: number }[]
  selected: string[]
  onToggle: (v: string) => void
  noun: string
  top?: number
}) {
  const [q, setQ] = useState('')
  const needle = q.trim().toLowerCase()
  const matching = needle ? options.filter((o) => o.label.toLowerCase().includes(needle)) : options
  const picked = options.filter((o) => selected.includes(o.value))
  const rest = matching.filter((o) => !selected.includes(o.value)).slice(0, Math.max(0, top - (needle ? 0 : picked.length)))
  const shown = needle ? rest : [...picked, ...rest]
  const hidden = matching.length - shown.filter((o) => !selected.includes(o.value) || needle).length
  return (
    <div className="space-y-2">
      {options.length > top && (
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field py-1 pl-8 text-xs"
            placeholder={`Search ${options.length} ${noun}`}
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
      )}
      {needle && picked.length > 0 && <Toggles options={picked} selected={selected} onToggle={onToggle} />}
      <Toggles options={shown} selected={selected} onToggle={onToggle} />
      {shown.length === 0 && <p className="text-xs text-slate-500">No {noun} match “{q}”.</p>}
      {hidden > 0 && !needle && <p className="text-[11px] text-slate-400">+{hidden} more: search to find them</p>}
    </div>
  )
}

/** The Filters button: opens a wide window; the ticks are applied only when Save is pressed. */
export function FilterButton({ count, onClick }: { count: number; onClick: () => void }) {
  return (
    <button type="button" className="btn-secondary" onClick={onClick}>
      <SlidersHorizontal className="h-4 w-4" />
      Filters
      {count > 0 && <span className="rounded-full bg-indigo-600 px-1.5 text-[11px] font-semibold leading-[18px] text-white">{count}</span>}
    </button>
  )
}

export function FilterDialog({
  open,
  filters,
  facets,
  profileReady,
  jobBoards,
  countFor,
  onSave,
  onClose,
}: {
  open: boolean
  filters: JobFilters
  facets: JobFacets | null
  profileReady: boolean
  jobBoards: boolean
  /** How many jobs these filters would show (the Save button shows it live). */
  countFor?: (f: JobFilters) => Promise<number>
  onSave: (f: JobFilters) => void
  onClose: () => void
}) {
  const [draft, setDraft] = useState<JobFilters>(filters)
  const [liveCount, setLiveCount] = useState<number | null>(null)

  useEffect(() => {
    if (open) setDraft(filters)
  }, [open, filters])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  // the Save button shows how many jobs the ticks would give: asked a moment after the last change
  useEffect(() => {
    if (!open || !countFor) return
    let stale = false
    setLiveCount(null)
    const t = window.setTimeout(() => {
      countFor(draft)
        .then((n) => !stale && setLiveCount(n))
        .catch(() => !stale && setLiveCount(null))
    }, 350)
    return () => {
      stale = true
      window.clearTimeout(t)
    }
  }, [open, draft, countFor])

  if (!open) return null

  const set = (patch: Partial<JobFilters>) => setDraft((d) => ({ ...d, ...patch }))
  // a group with only one choice cannot narrow anything: leave it out (unless something in it is ticked)
  const jobTypes = JOB_TYPE_ORDER.filter((k) => facets?.jobTypes[k])
  const showTypes = jobTypes.length > 1 || draft.jobTypes.length > 0
  const experience = EXPERIENCE_ORDER.filter((k) => facets?.experience[k])
  const showExperience = experience.length > 1 || draft.experience.length > 0
  const places = Object.entries(facets?.locations ?? {}).sort((a, b) => b[1] - a[1])
  const closing = facets?.closing ?? {}
  const hasClosing = Object.keys(closing).length > 0 || draft.closingWithinDays !== null
  const industries = Object.entries(facets?.industries ?? {}).sort((a, b) => b[1] - a[1])
  const companies = facets?.companies ?? []
  const v = facets?.verification ?? {}
  const e = facets?.eligibility ?? {}
  const confirmed = (v.official ?? 0) + (v.verified ?? 0)
  const all = Object.values(v).reduce((a, b) => a + (b ?? 0), 0)

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-3 sm:p-6" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Filters"
        className="card flex max-h-[94vh] w-full max-w-[1100px] flex-col overflow-hidden"
        onClick={(ev) => ev.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Filters</h2>
            <p className="text-xs text-slate-500">Tick what you want, then press Save. The numbers are jobs in the current search.</p>
          </div>
          <button type="button" className="btn-ghost px-2" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="border-b border-slate-100 px-6 py-3">
          <QuickFilters filters={draft} profileReady={profileReady} onChange={setDraft} />
        </div>

        {/* three columns that fit the window: no scrolling on a desktop screen (small screens still scroll) */}
        <div className="grid flex-1 grid-cols-1 gap-x-8 gap-y-5 overflow-y-auto px-6 py-5 md:grid-cols-3 lg:overflow-visible">
          <div className="min-w-0 space-y-5">
            <ColumnTitle>The advertisement and you</ColumnTitle>
            <Group title="Official advertisement">
              <Pills
                value={draft.verification}
                onChange={(v) => set({ verification: v })}
                options={[
                  { value: 'verified' as const, label: 'Confirmed only', count: confirmed },
                  { value: 'all' as const, label: 'All jobs', count: all },
                ]}
              />
            </Group>
            <Group title="Eligibility">
              {profileReady ? (
                <>
                  <Pills
                    value={draft.eligibility}
                    onChange={(v) => set({ eligibility: v })}
                    options={[
                      { value: null, label: 'Any' },
                      { value: 'possible' as const, label: 'Likely eligible', count: (e.eligible ?? 0) + (e.check ?? 0) },
                      { value: 'eligible' as const, label: 'Fully eligible', count: e.eligible ?? 0 },
                    ]}
                  />
                  <Check
                    label="Hide jobs I am not eligible for"
                    count={e.not_eligible}
                    checked={draft.hideNotEligible}
                    onChange={() => set({ hideNotEligible: !draft.hideNotEligible })}
                  />
                </>
              ) : (
                <p className="text-xs text-slate-500">Fill in your profile to check eligibility.</p>
              )}
            </Group>
            {profileReady && (
              <Group title="Match with your profile">
                <Pills
                  value={draft.minMatch}
                  onChange={(m) => set({ minMatch: m })}
                  options={[null, 40, 60, 75].map((m) => ({ value: m, label: m === null ? 'Any' : `${m}%+` }))}
                />
              </Group>
            )}
            {hasClosing && (
              <Group title="Apply by (last date)">
                <Pills
                  value={draft.closingWithinDays}
                  onChange={(d) => set({ closingWithinDays: d })}
                  options={([null, 3, 7, 14] as const).map((d) => ({
                    value: d,
                    label: d === null ? 'Any date' : `${d} days`,
                    count: d === null ? undefined : closing[String(d)] ?? 0,
                  }))}
                />
              </Group>
            )}
          </div>

          <div className="min-w-0 space-y-5">
            <ColumnTitle>When and what</ColumnTitle>
            <Group title="Time range">
              <Check
                label="Any time"
                checked={!draft.postedWithinDays}
                onChange={() => set({ postedWithinDays: draft.postedWithinDays ? null : 30, postedFrom: null, postedTo: null })}
              />
              {draft.postedWithinDays ? (
                <div className="px-1">
                  <DaysSlider compact value={draft.postedWithinDays} onChange={(d) => set({ postedWithinDays: d, postedFrom: null, postedTo: null })} />
                </div>
              ) : null}
            </Group>
            {showExperience && (
              <Group title="Experience required">
                <Toggles
                  options={experience.map((k) => ({ value: k, label: EXPERIENCE_LABELS[k] ?? k, count: facets?.experience[k] }))}
                  selected={draft.experience}
                  onToggle={(k) => set({ experience: toggle(draft.experience, k) })}
                />
              </Group>
            )}
            {showTypes && (
              <Group title="Job type">
                <Toggles
                  options={jobTypes.map((k) => ({ value: k, label: JOB_TYPE_LABELS[k] ?? k, count: facets?.jobTypes[k] }))}
                  selected={draft.jobTypes}
                  onToggle={(k) => set({ jobTypes: toggle(draft.jobTypes, k) })}
                />
              </Group>
            )}
            {jobBoards && (
              <Check
                label="Include job boards"
                checked={draft.includeJobBoards}
                onChange={() => set({ includeJobBoards: !draft.includeJobBoards })}
              />
            )}
          </div>

          <div className="min-w-0 space-y-5">
            <ColumnTitle>Where and who</ColumnTitle>
            {places.length > 1 && (
              <Group title="Location">
                <ChipPicker
                  noun="places"
                  options={places.map(([name, n]) => ({ value: name, label: name, count: n }))}
                  selected={draft.locations}
                  onToggle={(name) => set({ locations: toggle(draft.locations, name) })}
                />
              </Group>
            )}
            {companies.length > 1 && (
              <Group title="Company / source">
                <ChipPicker
                  noun="companies"
                  top={6}
                  options={companies.map((c) => ({ value: String(c.id ?? 0), label: c.name, count: c.count }))}
                  selected={draft.onlyCompanyIds.map(String)}
                  onToggle={(id) => set({ onlyCompanyIds: toggle(draft.onlyCompanyIds, Number(id)) })}
                />
              </Group>
            )}
            {industries.length > 1 && (
              <Group title="Industry">
                <ChipPicker
                  noun="industries"
                  top={6}
                  options={industries.map(([name, n]) => ({ value: name, label: name, count: n }))}
                  selected={draft.industries}
                  onToggle={(name) => set({ industries: toggle(draft.industries, name) })}
                />
              </Group>
            )}
            {places.length <= 1 && companies.length <= 1 && industries.length <= 1 && (
              <p className="text-xs text-slate-500">All the jobs found are in one place and from one source.</p>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-6 py-3">
          <button
            type="button"
            className="text-sm font-medium text-slate-500 hover:text-slate-800"
            onClick={() => setDraft({ ...DEFAULT_FILTERS, sort: draft.sort, verification: 'all' })}
          >
            Clear all
          </button>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="btn-accent"
              onClick={() => {
                onSave(draft)
                onClose()
              }}
            >
              {liveCount === null ? 'Show jobs' : `Show ${liveCount} ${liveCount === 1 ? 'job' : 'jobs'}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
