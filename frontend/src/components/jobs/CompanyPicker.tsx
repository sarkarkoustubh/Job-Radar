import { useEffect, useMemo, useState } from 'react'
import { Building2, Check, Loader2, Search, X } from 'lucide-react'
import { api, ApiError } from '../../api/client'
import type { Company } from '../../types/api'
import { CompanyLogo } from './CompanyLogo'

interface Props {
  open: boolean
  onClose: () => void
  onAdded: (companies: Company[]) => void
}

/** Searchable company directory. The user ticks several companies and adds them in one go. */
export function CompanyPicker({ open, onClose, onAdded }: Props) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Company[]>([])
  const [loading, setLoading] = useState(false)
  const [picked, setPicked] = useState<Set<number>>(new Set())
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [industry, setIndustry] = useState('')

  useEffect(() => {
    if (!open) return
    setLoading(true)
    const timer = setTimeout(() => {
      api
        .listCompanies(query, 200)
        .then(setResults)
        .catch(() => setError('Could not load companies.'))
        .finally(() => setLoading(false))
    }, 200)
    return () => clearTimeout(timer)
  }, [query, open])

  useEffect(() => {
    if (open) {
      setPicked(new Set())
      setError(null)
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  const industries = useMemo(
    () => Array.from(new Set(results.map((c) => c.industry).filter(Boolean) as string[])).sort(),
    [results],
  )
  const shown = industry ? results.filter((c) => c.industry === industry) : results

  function toggle(id: number) {
    setPicked((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  async function add() {
    if (!picked.size) return
    setSaving(true)
    setError(null)
    try {
      const selected = await api.addCompanies(Array.from(picked))
      onAdded(selected)
      onClose()
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : 'Could not add the companies.')
    } finally {
      setSaving(false)
    }
  }

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-900/40 p-4 sm:pt-16" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Add companies"
        className="card flex max-h-[80vh] w-full max-w-2xl flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Add companies</h2>
            <p className="text-xs text-slate-500">Pick one or more. Their open jobs are included in your searches.</p>
          </div>
          <button type="button" className="btn-ghost px-2" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex flex-col gap-2 border-b border-slate-100 px-5 py-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              autoFocus
              className="input-field pl-9"
              placeholder="Search companies, e.g. Amazon, Groww, Accenture"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select className="input-field sm:w-52" value={industry} onChange={(e) => setIndustry(e.target.value)}>
            <option value="">All industries</option>
            {industries.map((i) => (
              <option key={i} value={i}>
                {i}
              </option>
            ))}
          </select>
        </div>

        <div className="flex-1 overflow-y-auto px-2 py-2">
          {loading && !results.length ? (
            <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading companies…
            </div>
          ) : shown.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              No company found. You can add it with its careers page link instead.
            </div>
          ) : (
            <ul className="grid gap-1 sm:grid-cols-2">
              {shown.map((c) => {
                const checked = c.selected || picked.has(c.id)
                return (
                  <li key={c.id}>
                    <button
                      type="button"
                      disabled={c.selected}
                      onClick={() => toggle(c.id)}
                      className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors ${
                        checked ? 'bg-indigo-50' : 'hover:bg-slate-50'
                      } disabled:cursor-default`}
                    >
                      <span
                        className={`flex h-5 w-5 shrink-0 items-center justify-center rounded border ${
                          checked ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-300 bg-white'
                        } ${c.selected ? 'opacity-50' : ''}`}
                      >
                        {checked && <Check className="h-3.5 w-3.5" />}
                      </span>
                      <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="sm" />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-slate-900">{c.name}</span>
                        <span className="block truncate text-xs text-slate-500">
                          {c.selected ? 'Already in your list' : [c.industry, c.hq].filter(Boolean).join(' · ') || c.platform}
                        </span>
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        {error && <div className="mx-5 mb-2 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}

        <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-5 py-3">
          <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
            <Building2 className="h-3.5 w-3.5" />
            {picked.size ? `${picked.size} selected` : 'Nothing selected yet'}
          </span>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="button" className="btn-accent" disabled={!picked.size || saving} onClick={add}>
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Add {picked.size || ''} {picked.size === 1 ? 'company' : 'companies'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
