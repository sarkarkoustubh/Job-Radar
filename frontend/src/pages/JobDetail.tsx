import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Bookmark,
  Building2,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileText,
  Globe,
  Save,
  Send,
  Sparkles,
  StickyNote,
} from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../context/AppContext'
import type { JobDetail as JobDetailType } from '../types/api'
import { VerdictBadge } from '../components/VerdictBadge'
import { KeyFactsGrid } from '../components/KeyFactsGrid'
import { MatchChecklist } from '../components/MatchChecklist'
import { StateAuditTrail } from '../components/StateAuditTrail'
import { formatDate, formatDeadlineMeta } from '../utils/format'

export function JobDetail() {
  const { id } = useParams<{ id: string }>()
  const { activeProfileId, matchMode } = useApp()

  const [job, setJob] = useState<JobDetailType | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [trackerStatus, setTrackerStatus] = useState<string>('none')
  const [notes, setNotes] = useState('')
  const [savingTracker, setSavingTracker] = useState(false)
  const [trackerSavedToast, setTrackerSavedToast] = useState(false)

  const loadDetail = useCallback(async () => {
    if (!id) return
    setLoading(true)
    setError(null)
    try {
      const data = await api.getJobDetail(id, {
        profile_id: activeProfileId,
        mode: matchMode,
      })
      setJob(data)
      setTrackerStatus(data.tracker?.status || data.tracker_status || 'none')
      setNotes(data.tracker?.notes || '')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load job details')
    } finally {
      setLoading(false)
    }
  }, [id, activeProfileId, matchMode])

  useEffect(() => {
    loadDetail()
  }, [loadDetail])

  const persistTracker = async (nextStatus: string, nextNotes: string) => {
    if (!job) return
    setSavingTracker(true)
    try {
      await api.updateTracker(job.id, { status: nextStatus, notes: nextNotes })
      setTrackerStatus(nextStatus)
      setTrackerSavedToast(true)
      setTimeout(() => setTrackerSavedToast(false), 2000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save tracker state')
    } finally {
      setSavingTracker(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-5 w-28 rounded bg-slate-200" />
        <div className="card p-6 space-y-3">
          <div className="h-7 w-1/2 rounded bg-slate-200" />
          <div className="h-4 w-1/3 rounded bg-slate-100" />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3.5">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="card p-4 h-24 bg-slate-100" />
          ))}
        </div>
      </div>
    )
  }

  if (error || !job) {
    return (
      <div className="space-y-4">
        <Link to="/" className="btn-ghost -ml-2 w-fit">
          <ArrowLeft className="h-4 w-4" />
          Back to Jobs
        </Link>
        <div className="card p-8 text-center">
          <p className="text-sm text-rose-700 font-medium">{error || 'Job not found.'}</p>
        </div>
      </div>
    )
  }

  const deadline = formatDeadlineMeta(job.days_left, job.last_date)
  const isSaved = trackerStatus === 'saved'
  const isApplied = trackerStatus === 'applied'

  return (
    <div className="space-y-6">
      {/* Back navigation */}
      <div className="flex items-center justify-between gap-3">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Jobs List
        </Link>
        {trackerSavedToast && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-full px-3 py-1">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Saved to tracker
          </span>
        )}
      </div>

      {/* Header card */}
      <div className="card p-6">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <VerdictBadge verdict={job.verdict} size="md" />
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                  deadline.tone === 'urgent'
                    ? 'border-rose-200 bg-rose-50 text-rose-700'
                    : deadline.tone === 'closed'
                    ? 'border-slate-200 bg-slate-100 text-slate-500'
                    : 'border-slate-200 bg-slate-50 text-slate-700'
                }`}
              >
                {deadline.label}
              </span>
              {job.advt_no && (
                <span className="inline-flex items-center rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-xs font-mono text-slate-600">
                  Advt: {job.advt_no}
                </span>
              )}
            </div>

            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-slate-900">
              {job.post_title}
            </h1>

            <div className="flex items-center gap-2 text-sm text-slate-600">
              <Building2 className="h-4 w-4 text-slate-400 shrink-0" />
              <span className="font-medium">{job.organization}</span>
            </div>

            {job.verdict_summary && (
              <p className="text-sm text-slate-600 pt-1">{job.verdict_summary}</p>
            )}
          </div>

          {/* Save / Mark Applied actions */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={savingTracker}
              onClick={() => persistTracker(isSaved ? 'none' : 'saved', notes)}
              className={
                isSaved
                  ? 'inline-flex items-center gap-2 rounded-lg border border-indigo-300 bg-indigo-50 px-4 py-2 text-sm font-medium text-indigo-800 hover:bg-indigo-100 transition-colors'
                  : 'btn-secondary'
              }
            >
              <Bookmark className={`h-4 w-4 ${isSaved ? 'fill-indigo-600 text-indigo-600' : ''}`} />
              {isSaved ? 'Saved' : 'Save Job'}
            </button>

            <button
              type="button"
              disabled={savingTracker}
              onClick={() => persistTracker(isApplied ? 'saved' : 'applied', notes)}
              className={
                isApplied
                  ? 'inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 transition-colors'
                  : 'btn-primary'
              }
            >
              <CheckCircle2 className="h-4 w-4" />
              {isApplied ? 'Applied' : 'Mark Applied'}
            </button>
          </div>
        </div>
      </div>

      {/* Prominent AI Role Overview card */}
      <section className="rounded-2xl border border-indigo-200/90 bg-gradient-to-br from-indigo-50/70 via-white to-slate-50 p-6 shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <h2 className="text-base font-semibold text-slate-900">AI Role Overview</h2>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-[11px] font-semibold text-amber-900">
            AI-generated quick role guide — not written in official ad; verify below
          </span>
        </div>

        {job.ai_overview ? (
          <div className="space-y-4">
            <p className="text-sm leading-relaxed text-slate-700">{job.ai_overview.summary}</p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {job.ai_overview.day_to_day && job.ai_overview.day_to_day.length > 0 && (
                <div className="rounded-xl border border-slate-200/80 bg-white/90 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Typical Day-to-Day Duties
                  </h3>
                  <ul className="space-y-1.5 text-sm text-slate-700 list-disc pl-4">
                    {job.ai_overview.day_to_day.map((duty, i) => (
                      <li key={i}>{duty}</li>
                    ))}
                  </ul>
                </div>
              )}

              {job.ai_overview.career_path && (
                <div className="rounded-xl border border-slate-200/80 bg-white/90 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Career Growth Path
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-700">
                    {job.ai_overview.career_path}
                  </p>
                </div>
              )}
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            Role overview will appear here once generated for this post. Add a Gemini API key in{' '}
            <Link to="/settings" className="text-indigo-600 font-medium hover:underline">
              Settings
            </Link>{' '}
            for rich AI summaries.
          </p>
        )}
      </section>

      {/* Key Facts Grid */}
      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">Key Facts</h2>
        <KeyFactsGrid job={job} />
      </section>

      {/* Official Links Bar */}
      <section className="card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Official Documents &amp; Verified Links
            </h2>
            <p className="text-xs text-slate-500">
              Direct links to the official recruiting body and locally archived PDF evidence
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5">
          {job.official_pdf_url && (
            <a
              href={job.official_pdf_url}
              target="_blank"
              rel="noreferrer"
              className="btn-accent"
            >
              <FileText className="h-4 w-4" />
              Official Advertisement PDF
              <ExternalLink className="h-3.5 w-3.5 opacity-80" />
            </a>
          )}

          {job.local_pdf_url && (
            <a
              href={job.local_pdf_url}
              target="_blank"
              rel="noreferrer"
              className="btn-secondary border-emerald-200 bg-emerald-50/70 text-emerald-800 hover:bg-emerald-100"
            >
              <FileCheck2 className="h-4 w-4 text-emerald-600" />
              Open Cached Local PDF Copy
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}

          {job.official_page_url && (
            <a
              href={job.official_page_url}
              target="_blank"
              rel="noreferrer"
              className="btn-secondary"
            >
              <Globe className="h-4 w-4 text-slate-500" />
              Official Website Page
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}

          {job.apply_url && (
            <a href={job.apply_url} target="_blank" rel="noreferrer" className="btn-primary">
              <Send className="h-4 w-4" />
              Apply Online Link
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}

          {!job.official_pdf_url && !job.local_pdf_url && !job.official_page_url && !job.apply_url && (
            <span className="text-xs text-slate-500">
              No direct official URLs attached to this record.
            </span>
          )}
        </div>

        {/* Source Websites where discovered */}
        <div className="pt-3 border-t border-slate-100">
          <span className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
            Discovered On Source Website(s)
          </span>
          {job.sightings && job.sightings.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {job.sightings.map((s, idx) => (
                <a
                  key={idx}
                  href={s.listing_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/50 transition-colors"
                >
                  <Globe className="h-3.5 w-3.5 text-slate-400" />
                  <span className="font-medium">{s.source_name}</span>
                  {s.listed_date && (
                    <span className="text-slate-400">· {formatDate(s.listed_date)}</span>
                  )}
                  <ExternalLink className="h-3 w-3 text-slate-400" />
                </a>
              ))}
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              {(job.sources_seen || []).map((src) => (
                <span
                  key={src}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700"
                >
                  <Globe className="h-3.5 w-3.5 text-slate-400" />
                  {src}
                </span>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Eligibility & Match Proof */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            Your Eligibility Match Proof
          </h2>
          <MatchChecklist checklist={job.checklist} />
        </div>

        <div className="lg:col-span-5 space-y-5">
          {/* Official Eligibility Text */}
          <div className="card p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Official Eligibility Text (from Ad)
            </h3>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3.5 text-xs leading-relaxed text-slate-700 whitespace-pre-wrap max-h-80 overflow-y-auto">
              {job.raw_eligibility_text || 'No raw eligibility paragraph extracted.'}
            </div>
          </div>

          {/* Personal Notes */}
          <div className="card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <StickyNote className="h-4 w-4 text-slate-500" />
                <h3 className="text-sm font-semibold text-slate-900">Personal Notes</h3>
              </div>
              <button
                type="button"
                disabled={savingTracker}
                onClick={() => persistTracker(trackerStatus, notes)}
                className="btn-secondary py-1.5 px-3 text-xs"
              >
                <Save className="h-3.5 w-3.5" />
                Save Note
              </button>
            </div>
            <textarea
              rows={4}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Track documents needed, fee payment ref, exam syllabus notes..."
              className="input-field resize-y"
            />
          </div>
        </div>
      </section>

      {/* Advertisement State-Machine Audit Trail */}
      <StateAuditTrail currentState={job.ad_state} history={job.state_history || []} />
    </div>
  )
}
