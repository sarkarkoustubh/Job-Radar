import { useEffect, useState } from 'react'
import { AlertTriangle, Building2, CalendarRange, Check, Globe2, Landmark, Link2, Loader2, Pencil, Search, X } from 'lucide-react'
import { api, ApiError } from '../../api/client'
import type { Company } from '../../types/api'
import { CompanyLogo } from './CompanyLogo'
import { DaysSlider } from './Filters'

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

function byIndustry(list: Company[]): [string, Company[]][] {
  const out = new Map<string, Company[]>()
  for (const c of list) {
    const key = c.custom ? 'Added by you' : c.industry || 'Other'
    out.set(key, [...(out.get(key) ?? []), c])
  }
  return [...out.entries()].sort((a, b) => (a[0] === 'Added by you' ? -1 : b[0] === 'Added by you' ? 1 : b[1].length - a[1].length))
}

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

/** Step 1: the user ticks where to search, from every source in the app. Nothing is searched before that. */
export function SourceChooser({
  directory,
  picked,
  onChange,
  onFind,
  onCustomAdded,
}: {
  directory: Company[] | null
  picked: Set<number>
  onChange: (next: Set<number>) => void
  onFind: () => void
  onCustomAdded: (c: Company) => void
}) {
  const [query, setQuery] = useState('')
  const [showCustom, setShowCustom] = useState(false)
  const all = directory ?? []
  const q = query.trim().toLowerCase()
  const shown = q ? all.filter((c) => `${c.name} ${c.industry ?? ''}`.toLowerCase().includes(q)) : all
  const allPicked = all.length > 0 && all.every((c) => picked.has(c.id))

  function setMany(list: Company[], on: boolean) {
    const next = new Set(picked)
    for (const c of list) {
      if (on) next.add(c.id)
      else next.delete(c.id)
    }
    onChange(next)
  }

  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Step 1 · Choose where to look</h2>
          <p className="mt-0.5 text-sm text-slate-600">
            Tick the government bodies, job sites and companies you want. Then press Find jobs and pick a time range.
          </p>
        </div>
        <button type="button" className="btn-secondary py-1.5" onClick={() => setShowCustom((v) => !v)}>
          <Link2 className="h-4 w-4" />
          Add a careers page
        </button>
      </div>

      {showCustom && (
        <CustomCareersForm
          onAdded={(c) => {
            onCustomAdded(c)
            setShowCustom(false)
          }}
        />
      )}

      <div className="flex flex-col gap-3 border-b border-slate-100 bg-slate-50/60 px-5 py-3 sm:flex-row sm:items-center">
        <button
          type="button"
          className="inline-flex items-center gap-2 text-sm font-semibold text-slate-800"
          onClick={() => setMany(all, !allPicked)}
          disabled={!all.length}
        >
          <Tick checked={allPicked} partial={!allPicked && picked.size > 0} />
          Select everything ({all.length})
        </button>
        <div className="relative sm:ml-auto sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input-field py-1.5 pl-9" placeholder="Find a source by name" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
      </div>

      <div className="max-h-[58vh] space-y-6 overflow-y-auto px-5 py-4">
        {directory === null ? (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading the list…
          </div>
        ) : (
          SECTIONS.map((s) => {
            const list = shown.filter((c) => c.kind === s.kind)
            if (!list.length) return null
            const n = list.filter((c) => picked.has(c.id)).length
            const groups = s.kind === 'site' ? ([['', list]] as [string, Company[]][]) : byIndustry(list)
            return (
              <section key={s.kind}>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <button
                    type="button"
                    className="inline-flex items-center gap-2 text-sm font-semibold text-slate-900"
                    onClick={() => setMany(list, n !== list.length)}
                  >
                    <Tick checked={n === list.length} partial={n > 0 && n < list.length} />
                    <s.icon className="h-4 w-4 text-indigo-600" />
                    {s.title}
                  </button>
                  <span className="text-xs text-slate-500">
                    {n} of {list.length} · {s.hint}
                  </span>
                </div>
                <div className="mt-2 space-y-3 pl-7">
                  {groups.map(([industry, items]) => (
                    <div key={industry || s.kind}>
                      {industry && groups.length > 1 && (
                        <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">{industry}</p>
                      )}
                      <ul className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                        {items.map((c) => {
                          const on = picked.has(c.id)
                          return (
                            <li key={c.id} className="min-w-0">
                              <button
                                type="button"
                                onClick={() => setMany([c], !on)}
                                title={c.status === 'error' && c.statusMessage ? `${c.name}: ${c.statusMessage}` : c.name}
                                className={`flex w-full min-w-0 items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-sm transition-colors ${
                                  on ? 'border-indigo-200 bg-indigo-50/70 text-slate-900' : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                                }`}
                              >
                                <Tick checked={on} />
                                <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
                                <span className="min-w-0 flex-1 truncate">{c.name.replace(/\s*\((official)\)\s*$/i, '')}</span>
                                {c.status === 'error' && <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-500" />}
                              </button>
                            </li>
                          )
                        })}
                      </ul>
                    </div>
                  ))}
                </div>
              </section>
            )
          })
        )}
        {directory !== null && shown.length === 0 && (
          <p className="py-6 text-center text-sm text-slate-500">Nothing found. You can add a company with its careers page link.</p>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3">
        <span className="text-sm text-slate-600">
          {picked.size ? (
            <>
              <span className="font-semibold text-slate-900">{picked.size}</span> of {all.length} selected
            </>
          ) : (
            'Nothing selected yet'
          )}
        </span>
        <button type="button" className="btn-accent" disabled={!picked.size} onClick={onFind}>
          <Search className="h-4 w-4" />
          Find jobs
        </button>
      </div>
    </div>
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
    <div className="card flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-sm">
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
      <button type="button" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900" onClick={onChangeDays}>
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
            <h2 className="text-base font-semibold text-slate-900">Step 2 · How far back?</h2>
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
        Paste the link of any company’s careers or job list page. The hiring system behind it is found automatically.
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
