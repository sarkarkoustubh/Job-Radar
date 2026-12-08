import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react'
import type { SourceRunInfo } from '../types/api'
import { RunStatusBadge } from './VerdictBadge'
import { formatDate } from '../utils/format'

export function CoverageTable({ sourceRuns }: { sourceRuns: SourceRunInfo[] }) {
  if (!sourceRuns || sourceRuns.length === 0) {
    return (
      <div className="card p-6 text-center text-sm text-slate-500">
        No website run records for this scan yet.
      </div>
    )
  }

  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">Website</th>
              <th className="px-4 py-3 text-right">Pages Walked</th>
              <th className="px-4 py-3">Boundary Proof</th>
              <th className="px-4 py-3 text-right">Discovered</th>
              <th className="px-4 py-3 text-right">Evaluated</th>
              <th className="px-4 py-3 text-right">Failed</th>
              <th className="px-4 py-3 text-right">Coverage %</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {sourceRuns.map((sr) => {
              const bp = sr.boundary_proof
              const gaps = bp?.page_gaps ?? []
              const mathCheck = sr.discovered_count === sr.evaluated_count + sr.failed_count
              const pct = Number.isFinite(sr.coverage_percent)
                ? sr.coverage_percent.toFixed(1)
                : sr.discovered_count > 0
                ? ((sr.evaluated_count / sr.discovered_count) * 100).toFixed(1)
                : '100.0'

              return (
                <tr key={sr.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="px-4 py-3.5 align-top">
                    <div className="font-semibold text-slate-900">{sr.source_name}</div>
                    <div className="text-xs text-slate-500 font-mono">{sr.source_key}</div>
                    {sr.health_alert && (
                      <div className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-amber-800 bg-amber-50 border border-amber-200 rounded px-1.5 py-0.5">
                        <AlertTriangle className="h-3 w-3" />
                        {sr.health_alert}
                      </div>
                    )}
                    {sr.errors && sr.errors.length > 0 && (
                      <div className="mt-1 text-[11px] text-rose-700 max-w-xs">
                        {sr.errors[0]}
                      </div>
                    )}
                  </td>

                  <td className="px-4 py-3.5 text-right align-top font-mono text-slate-700">
                    {sr.pages_walked}
                    {gaps.length > 0 && (
                      <div className="text-[11px] text-rose-600 font-sans">
                        Gaps: p.{gaps.join(', ')}
                      </div>
                    )}
                  </td>

                  <td className="px-4 py-3.5 align-top max-w-xs">
                    {bp ? (
                      <div className="space-y-0.5 text-xs">
                        <div className="flex items-center gap-1.5 font-medium">
                          {bp.reached ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                          ) : (
                            <ShieldAlert className="h-3.5 w-3.5 text-rose-600 shrink-0" />
                          )}
                          <span className={bp.reached ? 'text-emerald-800' : 'text-rose-800'}>
                            {bp.reached ? 'Boundary Proven' : 'Boundary Incomplete'}
                          </span>
                        </div>
                        <div className="text-slate-600 leading-snug">{bp.stop_reason}</div>
                        {bp.oldest_item_date && (
                          <div className="text-[11px] text-slate-500">
                            Oldest seen: {formatDate(bp.oldest_item_date)} (p.{bp.last_page})
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="text-xs text-slate-400">Pending</span>
                    )}
                  </td>

                  <td className="px-4 py-3.5 text-right align-top font-semibold text-slate-900">
                    {sr.discovered_count}
                  </td>

                  <td className="px-4 py-3.5 text-right align-top font-semibold text-emerald-700">
                    {sr.evaluated_count}
                  </td>

                  <td className="px-4 py-3.5 text-right align-top font-semibold">
                    <span className={sr.failed_count > 0 ? 'text-rose-600' : 'text-slate-400'}>
                      {sr.failed_count}
                    </span>
                  </td>

                  <td className="px-4 py-3.5 text-right align-top">
                    <span
                      className={`font-semibold ${
                        Number(pct) >= 100 && sr.failed_count === 0
                          ? 'text-emerald-700'
                          : 'text-amber-700'
                      }`}
                    >
                      {pct}%
                    </span>
                    {!mathCheck && (
                      <div className="text-[10px] text-rose-600">
                        In-progress / delta
                      </div>
                    )}
                  </td>

                  <td className="px-4 py-3.5 align-top">
                    <RunStatusBadge status={sr.status} />
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
