import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, CheckCircle2, ExternalLink, Globe2, Loader2, X } from 'lucide-react'
import { api } from '../../api/client'
import type { JobSite, JobSitesResponse } from '../../types/api'

function fill(template: string, keywords: string, location: string): string {
  const q = keywords.trim() || 'jobs'
  const slug = (s: string) => encodeURIComponent(s.trim().toLowerCase().replace(/\s+/g, '-'))
  // path-style templates ("/{q}-jobs-in-{l}") take slugs; query-style ones take encoded text
  const pathStyle = /\/[^?]*\{q\}/.test(template)
  let url = template
    .replace('{q}', pathStyle ? slug(q) : encodeURIComponent(q))
    .replace('{l}', pathStyle ? slug(location || 'india') : encodeURIComponent(location.trim()))
  if (!location.trim()) url = url.replace(/-in-india$/, '')
  return url
}

const RELIABILITY_CLS: Record<string, string> = {
  Official: 'bg-emerald-50 text-emerald-700',
  High: 'bg-indigo-50 text-indigo-700',
  Medium: 'bg-slate-100 text-slate-600',
  'Leads only': 'bg-amber-50 text-amber-800',
}

function SiteRow({ site, keywords, location }: { site: JobSite; keywords: string; location: string }) {
  return (
    <li className="flex items-start gap-3 py-2">
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <a href={site.url} target="_blank" rel="noopener noreferrer" className="font-medium text-slate-900 hover:underline">
            {site.name}
          </a>
          <span className="text-xs text-slate-400">{site.domain}</span>
          {site.reliability && (
            <span className={`rounded-full px-1.5 text-[10px] font-medium ${RELIABILITY_CLS[site.reliability] ?? 'bg-slate-100'}`}>
              {site.reliability}
            </span>
          )}
        </p>
        {site.mode === 'auto' ? (
          <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-600">
            {site.status === 'error' ? (
              <>
                <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                Read automatically, but not available right now{site.statusMessage ? `: ${site.statusMessage}` : ''}
              </>
            ) : (
              <>
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                Read automatically{site.status === 'ok' ? ` · ${site.jobCount ?? 0} current jobs` : ' on your next search'}
              </>
            )}
          </p>
        ) : (
          <p className="mt-0.5 text-xs text-slate-500">{site.reason}</p>
        )}
      </div>
      {site.mode === 'link' && site.searchUrl && (
        <a
          href={fill(site.searchUrl, keywords, location)}
          target="_blank"
          rel="noopener noreferrer"
          className="btn-secondary shrink-0 py-1 text-xs"
        >
          Search there <ExternalLink className="h-3.5 w-3.5" />
        </a>
      )}
    </li>
  )
}

/** Every job website from the sources list, in a pop-up: the ones read automatically, and links for the others. */
export function AllSitesDialog({
  open,
  onClose,
  keywords,
  location,
}: {
  open: boolean
  onClose: () => void
  keywords: string
  location: string
}) {
  const [data, setData] = useState<JobSitesResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [tab, setTab] = useState<'auto' | 'link'>('link')

  useEffect(() => {
    if (!open) return
    setLoading(true)
    api
      .jobSites()
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false))
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  const groups = useMemo(() => {
    const out = new Map<string, JobSite[]>()
    for (const s of data?.sites ?? []) {
      if (s.mode !== tab) continue
      const key = s.category.split(' / ')[0]
      out.set(key, [...(out.get(key) ?? []), s])
    }
    return [...out.entries()]
  }, [data, tab])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="More job sites"
        className="card flex max-h-[88vh] w-full max-w-2xl flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Globe2 className="h-4 w-4 text-indigo-600" />
              More job sites
            </h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Sites that do not allow automated reading, or have no public job feed. “Search there” opens the same search on the site itself.
              The sites searched automatically are already in your results.
            </p>
          </div>
          <button type="button" className="btn-ghost px-2" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="overflow-y-auto px-5 pb-4 pt-3">
          <div className="inline-flex rounded-lg border border-slate-200 p-0.5 text-xs">
            {(['link', 'auto'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={`rounded-md px-3 py-1 font-medium ${tab === t ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'}`}
              >
                {t === 'auto' ? `Searched automatically${data ? ` (${data.auto})` : ''}` : `Open on the site${data ? ` (${data.links})` : ''}`}
              </button>
            ))}
          </div>
          {loading && !data ? (
            <div className="mt-3 flex items-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading…
            </div>
          ) : (
            <div className="mt-2 space-y-3">
              {groups.map(([category, sites]) => (
                <div key={category}>
                  <h4 className="mt-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{category}</h4>
                  <ul className="divide-y divide-slate-100">
                    {sites.map((s) => (
                      <SiteRow key={s.domain + s.name} site={s} keywords={keywords} location={location} />
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
