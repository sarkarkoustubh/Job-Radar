import type { JobMatch } from '../../types/api'

export function matchTone(score: number): { ring: string; text: string; bg: string; bar: string } {
  if (score >= 75) return { ring: '#059669', text: 'text-emerald-700', bg: 'bg-emerald-50', bar: 'bg-emerald-500' }
  if (score >= 55) return { ring: '#4f46e5', text: 'text-indigo-700', bg: 'bg-indigo-50', bar: 'bg-indigo-500' }
  if (score >= 35) return { ring: '#d97706', text: 'text-amber-700', bg: 'bg-amber-50', bar: 'bg-amber-500' }
  return { ring: '#94a3b8', text: 'text-slate-600', bg: 'bg-slate-100', bar: 'bg-slate-400' }
}

/** A circular match-percentage badge. */
export function MatchRing({ match, size = 52 }: { match: JobMatch; size?: number }) {
  const tone = matchTone(match.score)
  const stroke = size >= 60 ? 6 : 5
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  return (
    <div
      className="relative shrink-0"
      style={{ width: size, height: size }}
      title={`${match.label}${match.basis === 'title' ? ' (estimated from the job title)' : ''}`}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2e8f0" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={tone.ring}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${(c * match.score) / 100} ${c}`}
        />
      </svg>
      <span className={`absolute inset-0 flex flex-col items-center justify-center leading-none ${tone.text}`}>
        <span className={size >= 60 ? 'text-lg font-semibold' : 'text-sm font-semibold'}>
          {match.score}
          <span className="text-[0.65em]">%</span>
        </span>
        {match.basis === 'title' && <span className="mt-0.5 text-[9px] font-medium text-slate-400">est.</span>}
      </span>
    </div>
  )
}

const PART_LABELS: Record<string, string> = {
  skills: 'Skills',
  role: 'Role fit',
  experience: 'Experience',
  education: 'Education',
  location: 'Location',
}

/** Match details for the job panel: score, strengths, gaps and what to improve. */
export function MatchBreakdown({ match }: { match: JobMatch }) {
  const tone = matchTone(match.score)
  return (
    <section className={`rounded-xl border border-slate-200 p-4 ${tone.bg}`}>
      <div className="flex items-center gap-4">
        <MatchRing match={match} size={64} />
        <div className="min-w-0 flex-1">
          <p className={`text-base font-semibold ${tone.text}`}>{match.label}</p>
          <p className="text-xs text-slate-500">
            {match.basis === 'title'
              ? 'Estimated from the job title. The full description gives a more exact match.'
              : 'How well your profile fits this job description.'}
          </p>
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
        {Object.entries(match.parts).map(([key, value]) => (
          <div key={key} className="flex items-center gap-2 text-xs">
            <dt className="w-20 shrink-0 text-slate-600">{PART_LABELS[key] ?? key}</dt>
            <dd className="flex flex-1 items-center gap-2">
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200">
                <span className={`block h-full rounded-full ${matchTone(value ?? 0).bar}`} style={{ width: `${value}%` }} />
              </span>
              <span className="w-8 text-right tabular-nums text-slate-500">{value}%</span>
            </dd>
          </div>
        ))}
      </dl>

      {match.matchedSkills.length > 0 && (
        <div className="mt-4">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Your strengths for this job</h4>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {match.matchedSkills.map((s) => (
              <span key={s} className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
                ✓ {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {match.missingSkills.length > 0 && (
        <div className="mt-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Asked for, not in your profile</h4>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {match.missingSkills.map((s) => (
              <span key={s} className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
                {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {match.niceToHaveMissing.length > 0 && (
        <p className="mt-3 text-xs text-slate-600">
          <span className="font-medium">Nice to have:</span> {match.niceToHaveMissing.join(', ')}
        </p>
      )}

      {match.notes.length > 0 && (
        <ul className="mt-3 space-y-1 text-xs text-slate-700">
          {match.notes.map((n) => (
            <li key={n} className="flex gap-1.5">
              <span className="text-amber-500">•</span>
              {n}
            </li>
          ))}
        </ul>
      )}

    </section>
  )
}
