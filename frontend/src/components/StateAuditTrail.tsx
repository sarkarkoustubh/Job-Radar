import { AlertCircle, CheckCircle2, Circle } from 'lucide-react'
import type { StateHistoryEntry } from '../types/api'
import { formatDateTime } from '../utils/format'

const PIPELINE_STEPS = [
  'DISCOVERED',
  'LISTING_PAGE_READ',
  'OFFICIAL_LINK_FOUND',
  'OFFICIAL_DOC_DOWNLOADED',
  'TEXT_EXTRACTED',
  'POSTS_EXTRACTED',
  'EVALUATED',
]

export function StateAuditTrail({
  currentState,
  history,
}: {
  currentState: string
  history: StateHistoryEntry[]
}) {
  const seenMap = new Map<string, StateHistoryEntry>()
  for (const h of history || []) {
    if (h?.state) seenMap.set(h.state.toUpperCase(), h)
  }

  const normalizedCurrent = (currentState || '').toUpperCase()
  const isFailed = normalizedCurrent === 'FAILED'

  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Advertisement Audit Trail
          </h3>
          <p className="text-xs text-slate-500">
            Verified step-by-step state machine from discovery to official PDF evaluation
          </p>
        </div>
        <span className="text-xs font-mono text-slate-500">
          State: <strong className="text-slate-900">{normalizedCurrent || 'UNKNOWN'}</strong>
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
        {PIPELINE_STEPS.map((step) => {
          const entry = seenMap.get(step)
          const reached = Boolean(entry) || normalizedCurrent === step
          return (
            <div
              key={step}
              className={`rounded-lg border p-2.5 text-xs ${
                reached
                  ? 'border-emerald-200 bg-emerald-50/60 text-emerald-900'
                  : 'border-slate-200 bg-slate-50/70 text-slate-400'
              }`}
            >
              <div className="flex items-center gap-1.5 font-semibold text-[11px]">
                {reached ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                ) : (
                  <Circle className="h-3.5 w-3.5 shrink-0 text-slate-300" />
                )}
                <span className="truncate" title={step}>
                  {step.replace(/_/g, ' ')}
                </span>
              </div>
              <div className="mt-1 text-[10px] opacity-80 truncate">
                {entry?.timestamp || entry?.at
                  ? formatDateTime(entry.timestamp || entry.at)
                  : reached
                  ? 'Recorded'
                  : 'Pending'}
              </div>
            </div>
          )
        })}
      </div>

      {isFailed && (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <div>
            <span className="font-semibold">Pipeline stopped at FAILED: </span>
            <span>
              {seenMap.get('FAILED')?.detail ||
                (typeof seenMap.get('FAILED')?.evidence === 'string'
                  ? (seenMap.get('FAILED')?.evidence as string)
                  : 'See Coverage Proof ledger for retry options.')}
            </span>
          </div>
        </div>
      )}
    </div>
  )
}
