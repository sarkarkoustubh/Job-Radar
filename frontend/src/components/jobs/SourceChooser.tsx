import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Building2, CalendarRange, Check, ChevronDown, ExternalLink, Globe2, Landmark, Layers, Link2, Loader2, Pencil, Search, Sparkles, X } from 'lucide-react'
import { api, ApiError } from '../../api/client'
import type { Company } from '../../types/api'
import { CompanyLogo } from './CompanyLogo'
import { DaysSlider } from './Filters'
import { tiltProps } from './tilt'

const SECTIONS: { kind: Company['kind']; title: string; hint: string; icon: typeof Landmark }[] = [
  {
    kind: 'government',
    title: 'Government, public sector and academic',
    hint: 'Official notice boards and government job feeds',
    icon: Landmark,
  },
  { kind: 'site', title: 'Job sites', hint: 'Public job websites (each job is checked on the employer’s own site)', icon: Globe2 },
  { kind: 'company', title: 'Companies', hint: 'Read from each company’s own careers site', icon: Building2 },
]

function Tick({ checked, partial = false }: { checked: boolean; partial?: boolean }) {
  return (
    <span
      className={`flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded border ${
        checked || partial ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-300 bg-white'
      }`}
    >
      {checked ? <Check className="h-3 w-3" strokeWidth={3} /> : partial ? <span className="h-0.5 w-2 rounded bg-white" /> : null}
    </span>
  )
}

type Mode = 'company' | 'custom' | 'government' | 'both'

/** The four ways to look for jobs. Each one is a separate screen with its own list and search box. */
const MODES: {
  id: Mode
  title: string
  hint: string
  searchHint: string
  icon: typeof Landmark
  scope: (c: Company) => boolean
}[] = [
  {
    id: 'company',
    title: 'Companies',
    hint: 'Private companies and job websites',
    searchHint: 'Search a company, e.g. Google, TCS',
    icon: Building2,
    scope: (c) => !c.custom && c.kind !== 'government',
  },
  {
    id: 'custom',
    title: 'My own websites',
    hint: 'Paste any careers page link',
    searchHint: 'Search the pages you added',
    icon: Link2,
    scope: (c) => c.custom,
  },
  {
    id: 'government',
    title: 'Government & research',
    hint: 'Official notice boards, PSUs, universities',
    searchHint: 'Search UPSC, ISRO, SBI, IBPS…',
    icon: Landmark,
    scope: (c) => !c.custom && c.kind === 'government',
  },
  {
    id: 'both',
    title: 'Everything together',
    hint: 'Government and private in one search',
    searchHint: 'Search any source by name',
    icon: Layers,
    scope: () => true,
  },
]

const RANGES = [
  { days: 7, label: 'Last 7 days' },
  { days: 14, label: '2 weeks' },
  { days: 30, label: '30 days' },
  { days: 60, label: '2 months' },
  { days: 90, label: '3 months' },
]

/** Step 1: the user picks HOW to look (four simple choices), then ticks the sources. Nothing is searched before that. */
export function SourceChooser({
  directory,
  picked,
  onChange,
  initialDays,
  profileReady,
  eligibleOnly,
  onEligibleOnly,
  onFind,
  onCustomAdded,
}: {
  directory: Company[] | null
  picked: Set<number>
  onChange: (next: Set<number>) => void
  initialDays: number
  profileReady: boolean
  eligibleOnly: boolean
  onEligibleOnly: (on: boolean) => void
  onFind: (days: number) => void
  onCustomAdded: (c: Company) => void
}) {
  const [mode, setMode] = useState<Mode>('both')
  const [chosen, setChosen] = useState(false) // no option is selected until the user clicks one
  const [days, setDays] = useState(initialDays)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false) // the long list stays hidden until the user opens it or types a search
  const current = MODES.find((m) => m.id === mode)!
  const everything = directory ?? []
  const all = everything.filter(current.scope)
  const q = query.trim().toLowerCase()
  const shown = q ? all.filter((c) => `${c.name} ${c.industry ?? ''}`.toLowerCase().includes(q)) : all
  const allPicked = all.length > 0 && all.every((c) => picked.has(c.id))
  const pickedHere = all.filter((c) => picked.has(c.id)).length

  // only what is visible in the chosen mode is searched: drop ticks that belong to another mode
  useEffect(() => {
    if (directory === null) return
    const inScope = new Set(directory.filter(current.scope).map((c) => c.id))
    const kept = [...picked].filter((id) => inScope.has(id))
    if (kept.length !== picked.size) onChange(new Set(kept))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, directory])

  function switchMode(next: Mode) {
    setMode(next)
    setQuery('')
    setOpen(false)
    setChosen(true)
  }

  function setMany(list: Company[], on: boolean) {
    const next = new Set(picked)
    for (const c of list) {
      if (on) next.add(c.id)
      else next.delete(c.id)
    }
    onChange(next)
  }

  const columns = SECTIONS.map((s) => ({ s, list: shown.filter((c) => c.kind === s.kind && !c.custom) })).filter((x) => x.list.length > 0)
  const customList = mode === 'custom' ? shown : []

  return (
    <div className="card overflow-hidden">
      <div className="border-b border-slate-100 px-5 py-4">
        <div
          className={`mb-4 flex flex-wrap items-center gap-3 rounded-xl border px-4 py-3 ${
            eligibleOnly ? 'border-indigo-300 bg-indigo-50' : 'border-slate-200 bg-slate-50/60'
          }`}
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Sparkles className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-slate-900">Only jobs I can apply for</p>
            <p className="text-xs text-slate-600">
              {profileReady
                ? 'Checks every job against your resume and keeps only those you are eligible for, best match first. You can leave the sources below unticked to look everywhere.'
                : 'Fill in your profile or upload your resume first, so jobs can be checked against it.'}
            </p>
          </div>
          {profileReady ? (
            <button
              type="button"
              role="switch"
              aria-checked={eligibleOnly}
              aria-label="Only jobs I can apply for"
              onClick={() => onEligibleOnly(!eligibleOnly)}
              className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${eligibleOnly ? 'bg-indigo-600' : 'bg-slate-300'}`}
            >
              <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${eligibleOnly ? 'left-[22px]' : 'left-0.5'}`} />
            </button>
          ) : (
            <Link to="/profile" className="btn-accent py-1.5">
              Set up my profile
            </Link>
          )}
        </div>
        <h2 className="text-lg font-semibold text-slate-900">1 · Where do you want to look?</h2>
        <div role="tablist" className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {MODES.map((m) => {
            const on = chosen && m.id === mode
            const inScope = (directory ?? []).filter(m.scope)
            const jobs = inScope.reduce((n, c) => n + (c.jobCount || 0), 0)
            return (
              <button
                key={m.id}
                type="button"
                role="tab"
                aria-selected={on}
                onClick={() => switchMode(m.id)}
                {...tiltProps}
                className={`card-3d flex flex-col rounded-xl p-4 text-left ${
                  on ? '!border-indigo-500 !bg-indigo-50/70 ring-1 ring-indigo-500' : ''
                }`}
              >
                <span className="flex items-start justify-between">
                  <span className={`card-3d-pop flex h-10 w-10 items-center justify-center rounded-xl ${on ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-100 text-slate-600'}`}>
                    <m.icon className="h-5 w-5" />
                  </span>
                  <span className={`flex h-5 w-5 items-center justify-center rounded-full border-2 ${on ? 'border-indigo-600' : 'border-slate-300'}`}>
                    {on && <span className="h-2.5 w-2.5 rounded-full bg-indigo-600" />}
                  </span>
                </span>
                <span className="mt-3 block text-[15px] font-semibold text-slate-900">{m.title}</span>
                <span className="mt-0.5 block text-xs leading-snug text-slate-500">{m.hint}</span>
                <span className="mt-3 inline-flex w-fit rounded-md bg-white/80 px-2 py-0.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200">
                  {jobs > 0 ? `${jobs.toLocaleString()} jobs` : `${inScope.length} ${inScope.length === 1 ? 'source' : 'sources'}`}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {chosen && mode === 'custom' && (
        <CustomCareersForm
          onAdded={(c) => {
            onCustomAdded(c)
            setQuery('')
          }}
        />
      )}

      {!chosen && (
        <p className="px-5 py-6 text-center text-sm text-slate-500">Choose one of the four options above to begin. Nothing is selected yet.</p>
      )}

      {chosen && (mode !== 'custom' || all.length > 0) && (
        <div className="flex flex-col gap-3 border-b border-slate-100 bg-slate-50/60 px-5 py-3 sm:flex-row sm:items-center">
          <button
            type="button"
            className="inline-flex items-center gap-2 text-sm font-semibold text-slate-800"
            onClick={() => setMany(all, !allPicked)}
            disabled={!all.length}
          >
            <Tick checked={allPicked} partial={!allPicked && pickedHere > 0} />
            Select all ({all.length})
          </button>
          {mode !== 'custom' && (
            <button
              type="button"
              className="inline-flex items-center gap-1 text-sm font-medium text-indigo-700 hover:text-indigo-900"
              onClick={() => setOpen((v) => !v)}
            >
              {open ? 'Hide the list' : `Browse all ${all.length}`}
              <ChevronDown className={`h-4 w-4 transition-transform ${open ? 'rotate-180' : ''}`} />
            </button>
          )}
          <div className="relative sm:ml-auto sm:w-80">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input className="input-field py-1.5 pl-9" placeholder={current.searchHint} value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
        </div>
      )}

      {chosen && pickedHere > 0 && (
        <PickedStrip companies={all.filter((c) => picked.has(c.id))} onRemove={(c) => setMany([c], false)} onClear={() => setMany(all, false)} />
      )}

      {chosen && mode !== 'custom' && !open && !q && pickedHere === 0 && (
        <p className="px-5 py-4 text-sm text-slate-500">
          Type a name in the search box, press “Select all”, or choose “Browse all {all.length}” to tick sources one by one.
        </p>
      )}

      <div className={`max-h-[460px] overflow-y-auto px-5 py-4 ${!chosen || (mode !== 'custom' && !open && !q) ? 'hidden' : ''}`}>
        {directory === null ? (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading the list…
          </div>
        ) : mode === 'custom' ? (
          all.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">You have not added any website yet. Paste a careers page link above.</p>
          ) : (
            <SourceGrid list={customList} picked={picked} setMany={setMany} />
          )
        ) : shown.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">
            Nothing found. Try another name, or add a company with its careers page link under “My own websites”.
          </p>
        ) : (
          <div className={`grid gap-x-8 gap-y-6 ${COLS[Math.min(columns.length, 3)]}`}>
            {columns.map(({ s, list }) => (
              <SourceColumn key={s.kind} title={s.kind === 'government' ? 'Government jobs' : s.title} list={list} picked={picked} setMany={setMany} wide={columns.length === 1} />
            ))}
          </div>
        )}
      </div>

      <div className="flex flex-col gap-3 border-t border-slate-100 bg-slate-50/60 px-5 py-4 lg:flex-row lg:items-center">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-800">
            <CalendarRange className="h-4 w-4 text-indigo-600" />
            2 · How far back?
          </span>
          {RANGES.map((r) => (
            <button
              key={r.days}
              type="button"
              aria-pressed={days === r.days}
              onClick={() => setDays(r.days)}
              className={`rounded-full border px-3 py-1 text-sm transition-colors ${
                days === r.days ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-3 lg:ml-auto">
          <span className="text-sm text-slate-600">
            {pickedHere ? (
              <>
                <span className="font-semibold text-slate-900">{pickedHere}</span> of {all.length} selected
              </>
            ) : (
              eligibleOnly
              ? 'Every source will be searched'
              : 'Tick at least one source'
            )}
          </span>
          <button type="button" className="btn-accent" disabled={!pickedHere && !eligibleOnly} onClick={() => onFind(days)}>
            <Search className="h-4 w-4" />
            Find jobs
          </button>
        </div>
      </div>
    </div>
  )
}

const COLS: Record<number, string> = { 1: 'grid-cols-1', 2: 'md:grid-cols-2', 3: 'md:grid-cols-2 xl:grid-cols-3' }

/** One column of the source list: a small heading with its own tick-all, then plain rows. */
const NAMES_UP_TO = 6 // with more picked than this, the strip shows logos only (names on hover)
const STRIP_MAX = 60

const cleanName = (name: string) => name.replace(/\s*\((official)\)\s*$/i, '')

/** The picked sources, between the search row and the list: logo and name, or only logos when there are many. */
function PickedStrip({ companies, onRemove, onClear }: { companies: Company[]; onRemove: (c: Company) => void; onClear: () => void }) {
  const compact = companies.length > NAMES_UP_TO
  const shown = companies.slice(0, STRIP_MAX)
  return (
    <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 px-5 py-3" aria-label="Picked sources">
      <span className="mr-1 text-xs font-medium text-slate-500">
        Picked <span className="font-semibold text-slate-800">{companies.length}</span>
      </span>
      {shown.map((c) =>
        compact ? (
          <button
            key={c.id}
            type="button"
            onClick={() => onRemove(c)}
            title={`${cleanName(c.name)}: click to remove`}
            aria-label={`Remove ${cleanName(c.name)}`}
            className="group relative rounded-lg ring-1 ring-slate-200 transition hover:ring-rose-300"
          >
            <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="sm" />
            <span className="absolute -right-1 -top-1 hidden h-4 w-4 items-center justify-center rounded-full bg-rose-500 text-white group-hover:flex">
              <X className="h-3 w-3" />
            </span>
          </button>
        ) : (
          <span
            key={c.id}
            className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 py-0.5 pl-1 pr-1 text-xs text-indigo-900"
          >
            <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
            {cleanName(c.name)}
            <button type="button" className="rounded-full p-0.5 hover:bg-indigo-100" onClick={() => onRemove(c)} aria-label={`Remove ${cleanName(c.name)}`}>
              <X className="h-3 w-3" />
            </button>
          </span>
        ),
      )}
      {companies.length > STRIP_MAX && <span className="text-xs text-slate-500">+{companies.length - STRIP_MAX} more</span>}
      <button type="button" className="ml-1 text-xs font-medium text-slate-500 hover:text-slate-800" onClick={onClear}>
        Clear
      </button>
    </div>
  )
}

function SourceColumn({
  title,
  list,
  picked,
  setMany,
  wide,
}: {
  title: string
  list: Company[]
  picked: Set<number>
  setMany: (l: Company[], on: boolean) => void
  wide: boolean
}) {
  const n = list.filter((c) => picked.has(c.id)).length
  const groups = useMemo(() => {
    const clean = (c: Company) => c.name.replace(/\s*\((official)\)\s*$/i, '')
    const sorted = [...list].sort((x, y) => clean(x).localeCompare(clean(y), undefined, { sensitivity: 'base' }))
    if (sorted.length < 24) return [['', sorted]] as [string, Company[]][]
    const m = new Map<string, Company[]>()
    for (const c of sorted) {
      const ch = clean(c).trim().charAt(0).toUpperCase()
      const k = /[A-Z]/.test(ch) ? ch : '#'
      m.set(k, [...(m.get(k) ?? []), c])
    }
    return [...m.entries()]
  }, [list])
  return (
    <section className="min-w-0">
      <button
        type="button"
        className="mb-1.5 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400 hover:text-slate-600"
        onClick={() => setMany(list, n !== list.length)}
        title="Tick or untick this whole group"
      >
        <Tick checked={n === list.length} partial={n > 0 && n < list.length} />
        {title} <span className="font-normal normal-case tracking-normal">({n}/{list.length})</span>
      </button>
      {groups.map(([letter, items]) => (
        <div key={letter} className="mb-3 last:mb-0">
          {groups.length > 1 && (
            <div className="sticky top-0 z-10 -mx-1 mb-1.5 bg-white/95 px-1 py-0.5 text-xs font-bold text-indigo-600 backdrop-blur">{letter}</div>
          )}
          <ul className={`grid gap-1.5 ${wide ? 'sm:grid-cols-2 xl:grid-cols-3' : 'grid-cols-1'}`}>
            {items.map((c) => {
              const on = picked.has(c.id)
              return (
                <li key={c.id} className="min-w-0">
                  <button
                    type="button"
                    onClick={() => setMany([c], !on)}
                    title={c.linkOnly ? `${c.name}: ${c.linkOnly} Its careers page opens instead.` : c.status === 'error' && c.statusMessage ? `${c.name}: ${c.statusMessage}` : c.name}
                    className={`flex w-full min-w-0 items-center gap-2.5 rounded-lg border px-2.5 py-2 text-left text-sm transition-all duration-150 hover:-translate-y-px hover:shadow-sm ${
                      on ? 'border-indigo-300 bg-indigo-50 text-slate-900' : 'border-slate-200 bg-white text-slate-700 hover:border-indigo-200 hover:bg-slate-50'
                    }`}
                  >
                    <Tick checked={on} />
                    <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
                    <span className="min-w-0 flex-1 truncate">{c.name.replace(/\s*\((official)\)\s*$/i, '')}</span>
                    {c.linkOnly ? <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" /> : c.status === 'error' && <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-500" />}
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </section>
  )
}

function SourceGrid({ list, picked, setMany }: { list: Company[]; picked: Set<number>; setMany: (l: Company[], on: boolean) => void }) {
  return (
    <ul className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {list.map((c) => {
        const on = picked.has(c.id)
        return (
          <li key={c.id} className="min-w-0">
            <button
              type="button"
              onClick={() => setMany([c], !on)}
              title={c.linkOnly ? `${c.name}: ${c.linkOnly} Its careers page opens instead.` : c.status === 'error' && c.statusMessage ? `${c.name}: ${c.statusMessage}` : c.name}
              {...tiltProps}
              className={`card-3d flex w-full min-w-0 items-center gap-2 rounded-lg px-2.5 py-2 text-left text-sm [--lift-hover:-3px] ${
                on ? '!border-indigo-300 !bg-indigo-50/70 text-slate-900' : 'text-slate-700'
              }`}
            >
              <Tick checked={on} />
              <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
              <span className="min-w-0 flex-1 truncate">{c.name.replace(/\s*\((official)\)\s*$/i, '')}</span>
              {c.linkOnly ? <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" /> : c.status === 'error' && <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-500" />}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

/** After a search: one line saying where was searched, with a button to change it. */
export function SourceSummary({
  directory,
  picked,
  days,
  onChangeSources,
  onChangeDays,
}: {
  directory: Company[] | null
  picked: Set<number>
  days: number | null
  onChangeSources: () => void
  onChangeDays: () => void
}) {
  const names = (directory ?? []).filter((c) => picked.has(c.id)).map((c) => c.name.replace(/\s*\((official)\)\s*$/i, ''))
  const everything = directory !== null && names.length === directory.length
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white">
        <Search className="h-4 w-4" />
      </span>
      <span className="min-w-0 flex-1 text-slate-700">
        <span className="font-semibold text-slate-900">Searching {everything ? 'every source' : `${names.length} ${names.length === 1 ? 'source' : 'sources'}`}</span>
        {!everything && names.length > 0 && (
          <span className="text-slate-500">
            {' '}
            · {names.slice(0, 4).join(', ')}
            {names.length > 4 && ` and ${names.length - 4} more`}
          </span>
        )}
      </span>
      <button type="button" className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-200" onClick={onChangeDays}>
        <CalendarRange className="h-3.5 w-3.5" />
        {days ? `Last ${days} days` : 'Any time'}
      </button>
      <button type="button" className="btn-secondary py-1.5 text-xs" onClick={onChangeSources}>
        <Pencil className="h-3.5 w-3.5" />
        Change sources
      </button>
    </div>
  )
}

/** Step 2: how far back to look, from N days ago to today. */
export function TimeRangeDialog({
  open,
  initialDays,
  sourceCount,
  onClose,
  onConfirm,
}: {
  open: boolean
  initialDays: number
  sourceCount: number
  onClose: () => void
  onConfirm: (days: number) => void
}) {
  const [days, setDays] = useState(initialDays)
  useEffect(() => {
    if (open) setDays(initialDays)
  }, [open, initialDays])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label="Time range" className="card w-full max-w-lg p-6" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">How far back?</h2>
            <p className="mt-0.5 text-sm text-slate-600">
              Show jobs advertised from this many days ago until today, from {sourceCount} {sourceCount === 1 ? 'source' : 'sources'}.
            </p>
          </div>
          <button type="button" className="btn-ghost px-2" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-5">
          <DaysSlider value={days} onChange={setDays} />
        </div>
        <div className="mt-6 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn-accent" onClick={() => onConfirm(days)}>
            <Search className="h-4 w-4" />
            Find jobs
          </button>
        </div>
      </div>
    </div>
  )
}

function CustomCareersForm({ onAdded }: { onAdded: (c: Company) => void }) {
  const [url, setUrl] = useState('')
  const [name, setName] = useState('')
  const [adding, setAdding] = useState(false)
  const [message, setMessage] = useState<{ kind: 'warn' | 'error'; text: string } | null>(null)

  async function add(e: React.FormEvent) {
    e.preventDefault()
    if (!url.trim()) return
    setAdding(true)
    setMessage(null)
    try {
      const c = (await api.addCustomCompany(url.trim(), name.trim() || undefined)).company
      if (c.status === 'error') setMessage({ kind: 'warn', text: `${c.name} was added, but: ${c.statusMessage}` })
      onAdded(c)
    } catch (err) {
      setMessage({ kind: 'error', text: err instanceof ApiError ? err.detail : 'Could not add this careers page.' })
    } finally {
      setAdding(false)
    }
  }

  return (
    <form onSubmit={add} className="border-b border-slate-100 bg-slate-50/60 px-5 py-3">
      <p className="mb-2 text-xs text-slate-600">
        Paste the link of any company’s careers or job list page, then press Add. It will be ticked for you.
      </p>
      <div className="grid gap-2 sm:grid-cols-[2fr_1fr_auto]">
        <input className="input-field" placeholder="https://careers.company.com/jobs" value={url} onChange={(e) => setUrl(e.target.value)} required />
        <input className="input-field" placeholder="Company name (optional)" value={name} onChange={(e) => setName(e.target.value)} />
        <button type="submit" className="btn-accent" disabled={adding || !url.trim()}>
          {adding && <Loader2 className="h-4 w-4 animate-spin" />}
          {adding ? 'Checking…' : 'Add'}
        </button>
      </div>
      {message && <p className={`mt-2 text-sm ${message.kind === 'warn' ? 'text-amber-700' : 'text-rose-700'}`}>{message.text}</p>}
    </form>
  )
}
