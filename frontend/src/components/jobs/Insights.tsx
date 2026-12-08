import { useState } from 'react'
import { AlertCircle, Check, CheckCircle2, ClipboardCopy, Gift, ListChecks, Star, Target, Wand2 } from 'lucide-react'
import type { JobInsights, JobInsightSection } from '../../types/api'

const SECTION_ICONS: Record<JobInsightSection['key'], typeof ListChecks> = {
  responsibilities: Target,
  requirements: ListChecks,
  niceToHave: Star,
  perks: Gift,
}

/** The job at a glance: a short summary and the main points of each part of the description. */
export function KeyPoints({ insights }: { insights: JobInsights }) {
  if (!insights.summary && insights.sections.length === 0) return null
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4">
      <h3 className="text-sm font-semibold text-slate-900">The job at a glance</h3>
      {insights.summary && <p className="mt-1.5 text-sm leading-relaxed text-slate-700">{insights.summary}</p>}
      {insights.sections.length > 0 && (
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {insights.sections.map((s) => {
            const Icon = SECTION_ICONS[s.key] ?? ListChecks
            return (
              <div key={s.key}>
                <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <Icon className="h-3.5 w-3.5" />
                  {s.title}
                </h4>
                <ul className="mt-1.5 space-y-1">
                  {s.points.map((p) => (
                    <li key={p} className="flex gap-2 text-sm leading-snug text-slate-700">
                      <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-slate-400" />
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}

/** Personal advice: where the user fits, what is missing, and how to change the resume. */
export function FitAdvice({ insights }: { insights: JobInsights }) {
  const [copied, setCopied] = useState(false)
  const { strengths, gaps, resumeTips, keywords } = insights
  if (!strengths.length && !gaps.length && !resumeTips.length) return null

  function copyKeywords() {
    navigator.clipboard
      ?.writeText(keywords.join(', '))
      .then(() => {
        setCopied(true)
        setTimeout(() => setCopied(false), 1500)
      })
      .catch(() => null)
  }

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-4">
      <div className="grid gap-4 sm:grid-cols-2">
        {strengths.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4" /> Where you fit
            </h3>
            <ul className="mt-2 space-y-1.5">
              {strengths.map((s) => (
                <li key={s} className="flex gap-2 text-sm leading-snug text-slate-700">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                  {s}
                </li>
              ))}
            </ul>
          </div>
        )}
        {gaps.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-amber-800">
              <AlertCircle className="h-4 w-4" /> Gaps to work on
            </h3>
            <ul className="mt-2 space-y-2">
              {gaps.map((g) => (
                <li key={g.point} className="text-sm leading-snug">
                  <p className="text-slate-700">{g.point}</p>
                  {g.suggestion && <p className="mt-0.5 text-xs text-slate-500">{g.suggestion}</p>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {resumeTips.length > 0 && (
        <div className="rounded-lg bg-indigo-50/70 p-3">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold text-indigo-900">
            <Wand2 className="h-4 w-4" /> Improve your resume for this job
          </h3>
          <ol className="mt-2 space-y-1.5">
            {resumeTips.map((t, i) => (
              <li key={t} className="flex gap-2 text-sm leading-snug text-slate-700">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white text-[11px] font-semibold text-indigo-700 ring-1 ring-indigo-200">
                  {i + 1}
                </span>
                {t}
              </li>
            ))}
          </ol>
        </div>
      )}

      {keywords.length > 0 && (
        <div>
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Keywords to include, if true for you
            </h3>
            <button
              type="button"
              className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"
              onClick={copyKeywords}
            >
              {copied ? <Check className="h-3.5 w-3.5" /> : <ClipboardCopy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {keywords.map((k) => (
              <span key={k} className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                {k}
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

export function InsightsLoading() {
  return (
    <div className="animate-pulse space-y-2 rounded-xl border border-slate-200 bg-white p-4" aria-label="Reading the job">
      <div className="h-3 w-1/3 rounded bg-slate-200" />
      <div className="h-3 w-full rounded bg-slate-100" />
      <div className="h-3 w-5/6 rounded bg-slate-100" />
      <div className="h-3 w-2/3 rounded bg-slate-100" />
      <p className="pt-1 text-xs text-slate-400">Reading the job description…</p>
    </div>
  )
}
