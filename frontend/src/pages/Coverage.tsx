import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  ExternalLink,
  FileText,
  RefreshCw,
  RotateCw,
  Search,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../api/client'
import type { RunDetailResponse, RunSummary } from '../types/api'
import { CoverageTable } from '../components/CoverageTable'
import { AdStateBadge, RunStatusBadge } from '../components/VerdictBadge'
import { EmptyState } from '../components/EmptyState'
import { formatDate, formatDateTime } from '../utils/format'

export function Coverage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [selectedRunId, setSelectedRunId] = useState<number | null>(() => {
    const param = searchParams.get('run')
    return param ? Number(param) : null
  })
  const [detail, setDetail] = useState<RunDetailResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [retrying, setRetrying] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [ledgerFilter, setLedgerFilter] = useState<'all' | 'evaluated' | 'failed'>('all')
  const [ledgerSearch, setLedgerSearch] = useState('')

  const loadRuns = useCallback(async () => {
    setError(null)
    try {
      const list = await api.getRuns()
      setRuns(list)
      if (!selectedRunId && list.length > 0) {
        setSelectedRunId(list[0].id)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load scan runs')
    } finally {
      setLoading(false)
    }
  }, [selectedRunId])

  useEffect(() => {
    loadRuns()
  }, [loadRuns])

  const loadDetail = useCallback(async (runId: number) => {
    setLoading(true)
    setError(null)
    try {
      const d = await api.getRunDetail(runId)
      setDetail(d)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load run coverage report')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedRunId) {
      loadDetail(selectedRunId)
    }
  }, [selectedRunId, loadDetail])

  const handleRetryFailed = async () => {
    if (!selectedRunId) return
    setRetrying(true)
    setError(null)
    try {
      await api.retryFailedAds(selectedRunId)
      await loadDetail(selectedRunId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed')
    } finally {
      setRetrying(false)
    }
  }

  const ads = detail?.ads_ledger ?? []
  const evaluatedAdsCount = ads.filter((a) => a.state.toUpperCase() === 'EVALUATED').length
  const failedAdsCount = ads.filter((a) => a.state.toUpperCase() === 'FAILED').length

  const filteredAds = ads.filter((ad) => {
    const st = ad.state.toUpperCase()
    if (ledgerFilter === 'evaluated' && st !== 'EVALUATED') return false
    if (ledgerFilter === 'failed' && st !== 'FAILED') return false
    if (ledgerSearch.trim()) {
      const q = ledgerSearch.toLowerCase()
      const hay = `${ad.title} ${ad.organization || ''} ${ad.advt_no || ''} ${
        ad.failure_reason || ''
      } ${(ad.sources_seen || []).join(' ')}`.toLowerCase()
      return hay.includes(q)
    }
    return true
  })

  const runStatus = (detail?.run?.status || '').toUpperCase()
  const isComplete = runStatus === 'COMPLETE'

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Coverage Proof &amp; Audit Ledger
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Mathematical proof that every advertisement in the date window was discovered, read, and
            accounted for — zero silent skips.
          </p>
        </div>

        {runs.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Select scan run"
              className="input-field w-auto min-w-[240px]"
              value={selectedRunId ?? ''}
              onChange={(e) => {
                const next = Number(e.target.value)
                setSelectedRunId(next)
                setSearchParams({ run: String(next) })
              }}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  Scan #{r.id} · {formatDate(r.date_from)} → {formatDate(r.date_to)} ({r.status})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => selectedRunId && loadDetail(selectedRunId)}
              className="btn-secondary px-2.5"
              title="Refresh report"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {runs.length === 0 && !loading ? (
        <EmptyState
          icon={<ShieldCheck className="h-6 w-6" />}
          title="No scan runs recorded yet"
          description="Launch a date-range scan or upload an Employment News PDF to generate your first completeness proof and scanned ads ledger."
          action={
            <Link to="/scan" className="btn-accent">
              Go to Run Scan
            </Link>
          }
        />
      ) : detail ? (
        <>
          {/* Global COMPLETE / INCOMPLETE proof banner */}
          <div
            className={`rounded-2xl border p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
              isComplete
                ? 'border-emerald-200 bg-emerald-50/70'
                : runStatus === 'RUNNING' || runStatus === 'PENDING'
                ? 'border-indigo-200 bg-indigo-50/70'
                : 'border-rose-200 bg-rose-50/80'
            }`}
          >
            <div className="flex items-start gap-3">
              {isComplete ? (
                <ShieldCheck className="h-6 w-6 text-emerald-600 shrink-0 mt-0.5" />
              ) : (
                <ShieldAlert className="h-6 w-6 text-rose-600 shrink-0 mt-0.5" />
              )}
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-semibold text-slate-900">
                    Scan #{detail.run.id}:{' '}
                    {isComplete
                      ? '100% Completeness Verified'
                      : runStatus === 'RUNNING' || runStatus === 'PENDING'
                      ? 'Scan In Progress'
                      : 'Incomplete Coverage — Review Required'}
                  </h2>
                  <RunStatusBadge status={detail.run.status} />
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  Date range {formatDate(detail.run.date_from)} to {formatDate(detail.run.date_to)}{' '}
                  · Started {formatDateTime(detail.run.started_at)} · {ads.length} total unique
                  advertisements ({evaluatedAdsCount} evaluated, {failedAdsCount} failed)
                </p>
              </div>
            </div>

            {failedAdsCount > 0 && (
              <button
                type="button"
                disabled={retrying}
                onClick={handleRetryFailed}
                className="btn-secondary border-rose-300 bg-white text-rose-700 hover:bg-rose-50 shrink-0"
              >
                <RotateCw className={`h-4 w-4 ${retrying ? 'animate-spin' : ''}`} />
                Retry {failedAdsCount} Failed Ad{failedAdsCount === 1 ? '' : 's'}
              </button>
            )}
          </div>

          {/* Per-website Mathematical Completeness Table */}
          <section className="space-y-3">
            <h2 className="text-base font-semibold text-slate-900">
              Per-Website Completeness Proof
            </h2>
            <CoverageTable sourceRuns={detail.source_runs} />
          </section>

          {/* All Scanned Ads Ledger */}
          <section className="space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  All Scanned Ads Ledger ({ads.length})
                </h2>
                <p className="text-xs text-slate-500">
                  Every advertisement discovered in this scan, including failed/rejected reasons
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
                  {(
                    [
                      { key: 'all', label: `All (${ads.length})` },
                      { key: 'evaluated', label: `Evaluated (${evaluatedAdsCount})` },
                      { key: 'failed', label: `Failed (${failedAdsCount})` },
                    ] as const
                  ).map((f) => (
                    <button
                      key={f.key}
                      type="button"
                      onClick={() => setLedgerFilter(f.key)}
                      className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                        ledgerFilter === f.key
                          ? 'bg-slate-900 text-white'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>

                <div className="relative w-56">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400" />
                  <input
                    type="search"
                    value={ledgerSearch}
                    onChange={(e) => setLedgerSearch(e.target.value)}
                    placeholder="Filter ledger..."
                    className="input-field pl-8 py-1.5 text-xs"
                  />
                </div>
              </div>
            </div>

            <div className="card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Advertisement</th>
                      <th className="px-4 py-3">Sources</th>
                      <th className="px-4 py-3">State</th>
                      <th className="px-4 py-3">Extraction / Failure Reason</th>
                      <th className="px-4 py-3 text-right">Links / Posts</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {filteredAds.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-4 py-8 text-center text-xs text-slate-500">
                          No advertisements match this filter.
                        </td>
                      </tr>
                    ) : (
                      filteredAds.map((ad) => (
                        <tr key={ad.id} className="hover:bg-slate-50/70">
                          <td className="px-4 py-3.5 align-top max-w-sm">
                            <div className="font-semibold text-slate-900 leading-snug">
                              {ad.title}
                            </div>
                            <div className="mt-0.5 text-xs text-slate-500">
                              {ad.organization || 'Organisation pending'}
                              {ad.advt_no ? ` · Advt ${ad.advt_no}` : ''}
                            </div>
                          </td>
                          <td className="px-4 py-3.5 align-top">
                            <div className="flex flex-wrap gap-1">
                              {(ad.sources_seen || []).map((s) => (
                                <span
                                  key={s}
                                  className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                                >
                                  {s}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="px-4 py-3.5 align-top">
                            <AdStateBadge state={ad.state} />
                          </td>
                          <td className="px-4 py-3.5 align-top max-w-sm text-xs">
                            {ad.failure_reason ? (
                              <div className="flex items-start gap-1.5 text-rose-700">
                                <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                                <span>{ad.failure_reason}</span>
                              </div>
                            ) : (
                              <div className="text-slate-600 space-y-0.5">
                                <div>
                                  {ad.posts_count} post{ad.posts_count === 1 ? '' : 's'} extracted
                                </div>
                                {(ad.page_count || ad.chars_extracted) && (
                                  <div className="text-[11px] text-slate-400">
                                    {ad.page_count ? `${ad.page_count}p` : ''}
                                    {ad.chars_extracted
                                      ? ` · ${ad.chars_extracted.toLocaleString()} chars`
                                      : ''}
                                    {ad.ocr_used ? ' · OCR used' : ''}
                                  </div>
                                )}
                              </div>
                            )}
                          </td>
                          <td className="px-4 py-3.5 align-top text-right">
                            <div className="inline-flex flex-wrap items-center justify-end gap-2 text-xs">
                              {ad.local_pdf_url && (
                                <a
                                  href={ad.local_pdf_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-slate-600 hover:text-indigo-600 font-medium"
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                  PDF
                                </a>
                              )}
                              {ad.official_pdf_url && !ad.local_pdf_url && (
                                <a
                                  href={ad.official_pdf_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-slate-600 hover:text-indigo-600 font-medium"
                                >
                                  <ExternalLink className="h-3.5 w-3.5" />
                                  Official
                                </a>
                              )}
                              {ad.post_ids && ad.post_ids.length > 0 && (
                                <Link
                                  to={`/jobs/${ad.post_ids[0]}`}
                                  className="rounded-md bg-indigo-50 px-2.5 py-1 font-medium text-indigo-700 hover:bg-indigo-100"
                                >
                                  Open Job{ad.post_ids.length > 1 ? `s (${ad.post_ids.length})` : ''}
                                </Link>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </>
      ) : null}
    </div>
  )
}
