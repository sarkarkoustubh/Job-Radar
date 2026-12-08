import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import type { Verdict } from '../types/api'

export function VerdictBadge({
  verdict,
  size = 'sm',
}: {
  verdict: Verdict | string
  size?: 'sm' | 'md'
}) {
  const normalized = (verdict || '').toUpperCase()
  const padding = size === 'md' ? 'px-3 py-1 text-xs' : 'px-2.5 py-0.5 text-xs'
  const iconSize = size === 'md' ? 'h-4 w-4' : 'h-3.5 w-3.5'

  if (normalized === 'ELIGIBLE') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 font-medium text-emerald-800 ${padding}`}
      >
        <CheckCircle2 className={`${iconSize} text-emerald-600`} />
        Eligible
      </span>
    )
  }

  if (normalized === 'NEEDS_CHECK') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 font-medium text-amber-800 ${padding}`}
      >
        <HelpCircle className={`${iconSize} text-amber-600`} />
        Needs Check
      </span>
    )
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 font-medium text-rose-800 ${padding}`}
    >
      <XCircle className={`${iconSize} text-rose-600`} />
      Not Eligible
    </span>
  )
}

export function RunStatusBadge({ status }: { status: string }) {
  const s = (status || '').toUpperCase()
  if (s === 'COMPLETE') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
        <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
        COMPLETE
      </span>
    )
  }
  if (s === 'RUNNING' || s === 'PENDING') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-800">
        <span className="h-2 w-2 rounded-full bg-indigo-500 animate-pulse" />
        {s}
      </span>
    )
  }
  if (s === 'INCOMPLETE') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
        <ShieldAlert className="h-3.5 w-3.5 text-rose-600" />
        INCOMPLETE
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
      <AlertTriangle className="h-3.5 w-3.5 text-rose-600" />
      {s || 'FAILED'}
    </span>
  )
}

export function AdStateBadge({ state }: { state: string }) {
  const s = (state || '').toUpperCase()
  if (s === 'EVALUATED') {
    return (
      <span className="inline-flex items-center rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
        EVALUATED
      </span>
    )
  }
  if (s === 'FAILED') {
    return (
      <span className="inline-flex items-center rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-800">
        FAILED
      </span>
    )
  }
  return (
    <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
      {s || 'DISCOVERED'}
    </span>
  )
}
