import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, CheckCircle2, ChevronDown, ExternalLink, Globe2, Loader2 } from 'lucide-react'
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

/** Every job website from the sources list: the ones read automatically, and links for the others. */
export function AllSitesPanel({ keywords, location, refreshKey }: { keywords: string; location: string; refreshKey: number }) {
  const [open, setOpen] = useState(false)
  const [data, setData] = useState<JobSitesResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [tab, setTab] = useState<'auto' | 'link'>('auto')

  useEffect(() => {
    if (!open) return
    setLoading(true)
    api
      .jobSites()
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false))
  }, [open, refreshKey])

  const groups = useMemo(() => {
    const out = new Map<string, JobSite[]>()
    for (const s of data?.sites ?? []) {
      if (s.mode !== tab) continue
      const key = s.category.split(' / ')[0]
      out.set(key, [...(out.get(key) ?? []), s])
    }
    return [...out.entries()]
  }, [data, tab])

  return (
    <div className="card">
      <button
        type="button"
        className="flex w-full items-center gap-2 px-4 py-3 text-left"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <Globe2 className="h-4 w-4 text-indigo-600" />
        <span className="flex-1 text-sm font-semibold text-slate-900">
          All job sites
          {data && (
            <span className="ml-2 font-normal text-slate-500">
              {data.auto} searched automatically · {data.links} open on the site
            </span>
          )}
        </span>
        <ChevronDown className={`h-4 w-4 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div className="border-t border-slate-100 px-4 pb-4 pt-3">
          <p className="text-xs text-slate-600">
            Jobs from the sites searched automatically are shown above, once each, after checking them on the hiring
            organisation's own website. The other sites do not allow automated reading or have no public job feed; their
            buttons open the same search on the site itself.
          </p>
          <div className="mt-3 inline-flex rounded-lg border border-slate-200 p-0.5 text-xs">
            {(['auto', 'link'] as const).map((t) => (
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
            <div className="mt-2 max-h-[28rem] space-y-3 overflow-y-auto pr-1">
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
      )}
    </div>
  )
}
