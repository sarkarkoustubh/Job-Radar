import { Check, HelpCircle, Quote, X } from 'lucide-react'
import type { CriterionCheck } from '../types/api'

export function MatchChecklist({ checklist }: { checklist: CriterionCheck[] }) {
  if (!checklist || checklist.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-500">
        No criterion-level checklist available yet for this post.
      </div>
    )
  }

  return (
    <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white overflow-hidden">
      {checklist.map((item, idx) => {
        const iconBox =
          item.status === 'pass'
            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
            : item.status === 'fail'
            ? 'bg-rose-50 text-rose-700 border-rose-200'
            : 'bg-amber-50 text-amber-700 border-amber-200'

        const statusLabel =
          item.status === 'pass' ? 'Match' : item.status === 'fail' ? 'Mismatch' : 'Verify'

        return (
          <div key={`${item.criterion}-${idx}`} className="p-4 sm:px-5">
            <div className="flex items-start gap-3">
              <div
                className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${iconBox}`}
                title={statusLabel}
              >
                {item.status === 'pass' ? (
                  <Check className="h-3.5 w-3.5 stroke-[2.5]" />
                ) : item.status === 'fail' ? (
                  <X className="h-3.5 w-3.5 stroke-[2.5]" />
                ) : (
                  <HelpCircle className="h-3.5 w-3.5" />
                )}
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-900">{item.label}</span>
                  <span
                    className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${iconBox}`}
                  >
                    {statusLabel}
                  </span>
                </div>

                <div className="mt-1.5 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  <div className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-100">
                    <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                      Ad Requirement
                    </span>
                    <span className="mt-0.5 block text-slate-700">{item.requirement || '—'}</span>
                  </div>
                  <div className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-100">
                    <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                      Your Profile Value
                    </span>
                    <span className="mt-0.5 block text-slate-700">
                      {item.candidate_value || '—'}
                    </span>
                  </div>
                </div>

                {item.evidence_quote && (
                  <div className="mt-2.5 flex items-start gap-2 rounded-lg border-l-2 border-indigo-400 bg-indigo-50/40 px-3 py-2 text-xs text-slate-700">
                    <Quote className="h-3.5 w-3.5 shrink-0 text-indigo-400 mt-0.5" />
                    <p className="italic leading-relaxed">“{item.evidence_quote}”</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}
