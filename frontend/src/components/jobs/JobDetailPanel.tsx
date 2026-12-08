import { useEffect, useState } from 'react'
import { Briefcase, Building2, CalendarClock, CalendarDays, ExternalLink, Loader2, MapPin, Wallet, X } from 'lucide-react'
import { api } from '../../api/client'
import type { JobDetail, JobInsights, JobSummary } from '../../types/api'
import { postedLabel } from './format'
import { CompanyLogo } from './CompanyLogo'
import { MatchBreakdown } from './Match'
import { FitAdvice, InsightsLoading, KeyPoints } from './Insights'
import { OfficialSection } from './Official'

interface Props {
  job: JobSummary | null
  onClose: () => void
}

/** Side panel with the full job description, loaded when the job is opened. */
export function JobDetailPanel({ job, onClose }: Props) {
  const [detail, setDetail] = useState<JobDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [insights, setInsights] = useState<JobInsights | null>(null)
  const [insightsLoading, setInsightsLoading] = useState(false)
  const [showFull, setShowFull] = useState(false)

  useEffect(() => {
    if (!job) return
    let live = true
    setDetail(null)
    setInsights(null)
    setShowFull(false)
    setError(null)
    setLoading(true)
    api
      .getJob(job.id)
      .then((d) => {
        if (!live) return
        setDetail(d)
        // the description is now saved, so the key points and advice can be worked out
        setInsightsLoading(true)
        return api
          .getJobInsights(job.id)
          .then((i) => live && setInsights(i))
          .catch(() => null)
          .finally(() => live && setInsightsLoading(false))
      })
      .catch(() => live && setError('Could not load this job. Open it on the company site instead.'))
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
  }, [job])

  useEffect(() => {
    if (!job) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [job, onClose])

  if (!job) return null
  const d = detail ?? job
  const facts = [
    { icon: Building2, text: d.company },
    { icon: MapPin, text: d.isRemote && !/remote/i.test(d.location) ? `${d.location || ''} (Remote)`.trim() : d.location },
    { icon: Briefcase, text: [d.employmentType, d.experienceLevel, d.department].filter(Boolean).join(' · ') },
    { icon: Wallet, text: d.salary },
    { icon: CalendarDays, text: postedLabel(d.postedAt) },
    {
      icon: CalendarClock,
      text: d.applyBy
        ? `Apply by ${new Date(d.applyBy + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}`
        : '',
    },
  ].filter((f) => f.text)

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30" onClick={onClose}>
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={job.title}
        className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-5">
          <CompanyLogo name={d.company} logoUrl={d.logoUrl} size="lg" />
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold leading-snug text-slate-900">{d.title}</h2>
            <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1.5">
              {facts.map(({ icon: Icon, text }, i) => (
                <li key={i} className="inline-flex items-center gap-1.5 text-sm text-slate-600">
                  <Icon className="h-4 w-4 text-slate-400" />
                  {text}
                </li>
              ))}
            </ul>
          </div>
          <button type="button" className="btn-ghost shrink-0 px-2" onClick={onClose} aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5">
          <div className="space-y-4">
            <OfficialSection job={d} />
            {detail?.match && <MatchBreakdown match={detail.match} />}
            {insightsLoading && <InsightsLoading />}
            {insights && <FitAdvice insights={insights} />}
            {insights && <KeyPoints insights={insights} />}
          </div>

          <div className="mt-6">
            {loading ? (
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" /> Loading the job description…
              </div>
            ) : error || detail?.detailError ? (
              <div className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">{error || detail?.detailError}</div>
            ) : detail?.description ? (
              (() => {
                const collapsible = Boolean(insights?.sections.length) && detail.description.length > 600
                const open = !collapsible || showFull
                return (
                  <>
                    <h3 className="mb-2 text-sm font-semibold text-slate-900">Full job description</h3>
                    <div className="relative">
                      <div
                        className={`whitespace-pre-line text-sm leading-relaxed text-slate-700 ${open ? '' : 'max-h-40 overflow-hidden'}`}
                      >
                        {detail.description}
                      </div>
                      {!open && (
                        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-white" />
                      )}
                    </div>
                    {collapsible && (
                      <button
                        type="button"
                        className="mt-2 text-sm font-medium text-indigo-700 hover:text-indigo-900"
                        onClick={() => setShowFull((v) => !v)}
                      >
                        {showFull ? 'Show less' : 'Read the full description'}
                      </button>
                    )}
                  </>
                )
              })()
            ) : detail?.officialText ? (
              <>
                <h3 className="mb-2 text-sm font-semibold text-slate-900">Text of the official advertisement</h3>
                <div className="max-h-96 overflow-y-auto whitespace-pre-line rounded-lg border border-slate-100 p-3 text-sm leading-relaxed text-slate-700">
                  {detail.officialText}
                </div>
              </>
            ) : (
              <div className="text-sm text-slate-500">The full description is on the organisation's site.</div>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-6 py-4">
          <span className="text-xs text-slate-500">Found on {d.source}</span>
          <div className="flex gap-2">
            {d.officialUrl && d.officialUrl !== d.url && (
              <a href={d.url} target="_blank" rel="noopener noreferrer" className="btn-secondary">
                Listing
              </a>
            )}
            <a href={d.officialUrl ?? d.url} target="_blank" rel="noopener noreferrer" className="btn-accent">
              {d.officialUrl ? 'Official advertisement' : 'View and apply'}
              <ExternalLink className="h-4 w-4" />
            </a>
          </div>
        </div>
      </aside>
    </div>
  )
}
