import { AlertTriangle, CheckCircle2, CircleHelp, ExternalLink, FileText, Loader2, ShieldCheck, XCircle } from 'lucide-react'
import type { EligibilityCheck, EligibilityResult, JobSummary } from '../../types/api'

/** Where the job was confirmed: the organisation's own website, or not (yet). */
export function VerifyBadge({ job }: { job: JobSummary }) {
  const s = job.verifyStatus
  const base = 'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium'
  if (s === 'official')
    return (
      <span className={`${base} bg-emerald-50 text-emerald-700`} title={job.verifyNote ?? undefined}>
        <ShieldCheck className="h-3 w-3" /> Official website
      </span>
    )
  if (s === 'verified')
    return (
      <span className={`${base} bg-emerald-50 text-emerald-700`} title={job.verifyNote ?? undefined}>
        <ShieldCheck className="h-3 w-3" /> Confirmed on {job.officialSite ?? 'the official website'}
      </span>
    )
  if (s === 'pending')
    return (
      <span className={`${base} bg-slate-100 text-slate-600`}>
        <Loader2 className="h-3 w-3 animate-spin" /> Checking the official website
      </span>
    )
  if (s === 'error')
    return (
      <span className={`${base} bg-slate-100 text-slate-600`} title={job.verifyNote ?? undefined}>
        <CircleHelp className="h-3 w-3" /> Website did not answer; will check again
      </span>
    )
  return (
    <span className={`${base} bg-amber-50 text-amber-800`} title={job.verifyNote ?? undefined}>
      <AlertTriangle className="h-3 w-3" /> Not confirmed on an official website
    </span>
  )
}

const ELIGIBILITY_STYLE: Record<string, { text: string; cls: string }> = {
  eligible: { text: 'Eligible', cls: 'bg-emerald-600 text-white' },
  check: { text: 'Likely eligible', cls: 'bg-amber-100 text-amber-900' },
  not_eligible: { text: 'Not eligible', cls: 'bg-rose-100 text-rose-800' },
  closed: { text: 'Closed', cls: 'bg-rose-100 text-rose-800' },
  pending: { text: 'Checking eligibility', cls: 'bg-slate-100 text-slate-600' },
}

export function EligibilityPill({ result }: { result: EligibilityResult | null }) {
  if (!result) return null
  const style = ELIGIBILITY_STYLE[result.status]
  if (!style) return null
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${style.cls}`}
      title={result.summary}
    >
      {result.status === 'pending' && <Loader2 className="h-3 w-3 animate-spin" />}
      {style.text}
    </span>
  )
}

const CHECK_ICON = {
  pass: <CheckCircle2 className="h-4 w-4 text-emerald-600" />,
  fail: <XCircle className="h-4 w-4 text-rose-600" />,
  partial: <CircleHelp className="h-4 w-4 text-amber-600" />,
  check: <CircleHelp className="h-4 w-4 text-amber-600" />,
}

function CheckRow({ c }: { c: EligibilityCheck }) {
  return (
    <li className="flex gap-3 py-2.5">
      <span className="mt-0.5 shrink-0">{CHECK_ICON[c.status]}</span>
      <div className="min-w-0 flex-1 text-sm">
        <p className="font-medium text-slate-900">{c.label}</p>
        <p className="text-slate-700">
          <span className="text-slate-500">Asked: </span>
          {c.required}
        </p>
        <p className="text-slate-700">
          <span className="text-slate-500">You: </span>
          {c.yours}
        </p>
        {c.quote && (
          <blockquote className="mt-1 border-l-2 border-slate-200 pl-2 text-xs italic text-slate-500">“{c.quote}”</blockquote>
        )}
      </div>
    </li>
  )
}

/** The official advertisement and the eligibility checked against it, for the job's detail panel. */
export function OfficialSection({ job }: { job: JobSummary }) {
  const e = job.eligibility
  const isPdf = /\.pdf(\?|$)/i.test(job.officialUrl ?? '')
  const tone =
    e?.status === 'eligible'
      ? 'border-emerald-200 bg-emerald-50/60'
      : e?.status === 'not_eligible' || e?.status === 'closed'
        ? 'border-rose-200 bg-rose-50/50'
        : 'border-slate-200 bg-slate-50/60'
  return (
    <section className={`rounded-xl border p-4 ${tone}`}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-slate-900">Official advertisement</h3>
        <VerifyBadge job={job} />
        <EligibilityPill result={e} />
      </div>
      {job.verifyNote && <p className="mt-1 text-xs text-slate-600">{job.verifyNote}</p>}
      {job.officialUrl && (
        <a
          href={job.officialUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-flex items-center gap-1.5 text-sm font-medium text-indigo-700 hover:text-indigo-900"
        >
          <FileText className="h-4 w-4" />
          {isPdf ? 'Open the advertisement (PDF)' : 'Open on the official website'}
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
      )}
      {e && e.status !== 'pending' && <p className="mt-3 text-sm text-slate-800">{e.summary}</p>}
      {e?.post && <p className="text-xs text-slate-500">Checked for the post: {e.post}</p>}
      {e?.checks && e.checks.length > 0 && <ul className="mt-2 divide-y divide-slate-200/70">{e.checks.map((c) => <CheckRow key={c.key} c={c} />)}</ul>}
      {e?.posts && e.posts.length > 1 && (
        <p className="mt-2 text-xs text-slate-500">
          This advertisement has {e.posts.length} posts; the checks above are for the one that suits you best.
        </p>
      )}
      {(e?.status === 'eligible' || e?.status === 'check') && (
        <p className="mt-3 text-xs text-slate-500">
          Category, PwD and ex-serviceman rules are taken from your profile. Always read the full advertisement before applying.
        </p>
      )}
      {job.alsoOn.length > 0 && (
        <p className="mt-3 text-xs text-slate-600">
          Also listed on{' '}
          {job.alsoOn.map((a, i) => (
            <span key={a.id}>
              {i > 0 && ', '}
              <a href={a.url} target="_blank" rel="noopener noreferrer" className="underline hover:text-slate-900">
                {a.source}
              </a>
            </span>
          ))}
        </p>
      )}
    </section>
  )
}
