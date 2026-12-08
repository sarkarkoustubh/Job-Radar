import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  CalendarRange,
  CheckSquare,
  FileUp,
  Play,
  RefreshCw,
  RotateCw,
  ShieldCheck,
  Square,
  UploadCloud,
} from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../context/AppContext'
import type { RunDetailResponse, RunSummary, SourceItem } from '../types/api'
import { CoverageTable } from '../components/CoverageTable'
import { RunStatusBadge } from '../components/VerdictBadge'
import { formatDate, formatDateTime, isoDateOffset } from '../utils/format'

export function RunScan() {
  const { activeProfileId } = useApp()

  const [dateFrom, setDateFrom] = useState(() => isoDateOffset(-7))
  const [dateTo, setDateTo] = useState(() => isoDateOffset(0))
  const [sources, setSources] = useState<SourceItem[]>([])
  const [selectedSourceIds, setSelectedSourceIds] = useState<number[]>([])

  const [runs, setRuns] = useState<RunSummary[]>([])
  const [activeRunId, setActiveRunId] = useState<number | null>(null)
  const [activeRunDetail, setActiveRunDetail] = useState<RunDetailResponse | null>(null)

  const [launching, setLaunching] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)

  const loadInitial = useCallback(async () => {
    try {
      const [srcList, runList] = await Promise.all([api.getSources(), api.getRuns()])
      setSources(srcList)
      setSelectedSourceIds((prev) =>
        prev.length > 0 ? prev : srcList.filter((s) => s.enabled).map((s) => s.id)
      )
      setRuns(runList)
      if (!activeRunId && runList.length > 0) {
        setActiveRunId(runList[0].id)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sources/runs')
    }
  }, [activeRunId])

  useEffect(() => {
    loadInitial()
  }, [loadInitial])

  const fetchRunDetail = useCallback(async (runId: number) => {
    try {
      const detail = await api.getRunDetail(runId)
      setActiveRunDetail(detail)
      return detail
    } catch {
      return null
    }
  }, [])

  // Live polling while active run is PENDING or RUNNING
  useEffect(() => {
    if (!activeRunId) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | null = null

    async function poll() {
      if (cancelled || !activeRunId) return
      const detail = await fetchRunDetail(activeRunId)
      const status = (detail?.run?.status || '').toUpperCase()
      if (!cancelled && (status === 'PENDING' || status === 'RUNNING')) {
        timer = setTimeout(poll, 2000)
      } else if (!cancelled) {
        api.getRuns().then(setRuns).catch(() => {})
      }
    }

    poll()
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
    }
  }, [activeRunId, fetchRunDetail])

  const toggleSource = (id: number) => {
    setSelectedSourceIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    )
  }

  const handleLaunchScan = async (e: React.FormEvent) => {
    e.preventDefault()
    if (selectedSourceIds.length === 0) {
      setError('Select at least one website to scan.')
      return
    }
    setError(null)
    setSuccessMsg(null)
    setLaunching(true)
    try {
      const run = await api.startRun({
        date_from: dateFrom,
        date_to: dateTo,
        source_ids: selectedSourceIds,
        profile_id: activeProfileId,
      })
      setActiveRunId(run.id)
      setSuccessMsg(`Scan #${run.id} launched for ${dateFrom} to ${dateTo}.`)
      const updatedRuns = await api.getRuns()
      setRuns(updatedRuns)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to launch scan')
    } finally {
      setLaunching(false)
    }
  }

  const handlePdfUpload = async (file: File) => {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Please upload a PDF file (Employment News e-paper or official recruitment PDF).')
      return
    }
    setError(null)
    setSuccessMsg(null)
    setUploading(true)
    try {
      const run = await api.uploadRunPdf({
        file,
        date_from: dateFrom,
        date_to: dateTo,
        profile_id: activeProfileId,
      })
      setActiveRunId(run.id)
      setSuccessMsg(`Uploaded "${file.name}" — processing as Scan #${run.id}.`)
      const updatedRuns = await api.getRuns()
      setRuns(updatedRuns)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF upload failed')
    } finally {
      setUploading(false)
    }
  }

  const handleRetryFailed = async (runId: number) => {
    setRetrying(true)
    setError(null)
    try {
      await api.retryFailedAds(runId)
      setSuccessMsg(`Retrying failed advertisements in Scan #${runId}...`)
      await fetchRunDetail(runId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed')
    } finally {
      setRetrying(false)
    }
  }

  const failedCount =
    activeRunDetail?.ads_ledger?.filter((a) => a.state.toUpperCase() === 'FAILED').length ?? 0
  const isLiveRunning =
    activeRunDetail?.run?.status === 'RUNNING' || activeRunDetail?.run?.status === 'PENDING'

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Run Date-Range Scan</h1>
        <p className="mt-1 text-sm text-slate-500">
          Walk every listing in your date window to official PDFs with mathematical completeness
          proof, or drop an Employment News / official advertisement PDF directly.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {successMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: Website Scan Launcher */}
        <form onSubmit={handleLaunchScan} className="lg:col-span-7 card p-6 space-y-5">
          <div className="flex items-center gap-2">
            <CalendarRange className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">Website Date-Range Scan</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">From Date</label>
              <input
                type="date"
                className="input-field"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label-text">To Date</label>
              <input
                type="date"
                className="input-field"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                required
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {[
              { label: 'Last 3 Days', offset: -3 },
              { label: 'Last 7 Days', offset: -7 },
              { label: 'Last 14 Days', offset: -14 },
              { label: 'Last 30 Days', offset: -30 },
            ].map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => {
                  setDateFrom(isoDateOffset(preset.offset))
                  setDateTo(isoDateOffset(0))
                }}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition-colors"
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="label-text mb-0">
                Websites to Scan ({selectedSourceIds.length} of {sources.length} selected)
              </label>
              <div className="flex items-center gap-3 text-xs">
                <button
                  type="button"
                  onClick={() => setSelectedSourceIds(sources.map((s) => s.id))}
                  className="text-indigo-600 hover:underline font-medium"
                >
                  Select All
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedSourceIds([])}
                  className="text-slate-500 hover:underline"
                >
                  Clear
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {sources.map((src) => {
                const checked = selectedSourceIds.includes(src.id)
                return (
                  <button
                    key={src.id}
                    type="button"
                    onClick={() => toggleSource(src.id)}
                    className={`flex items-center gap-2.5 rounded-lg border px-3 py-2.5 text-left text-xs transition-colors ${
                      checked
                        ? 'border-indigo-300 bg-indigo-50/60 text-slate-900'
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {checked ? (
                      <CheckSquare className="h-4 w-4 text-indigo-600 shrink-0" />
                    ) : (
                      <Square className="h-4 w-4 text-slate-300 shrink-0" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold truncate">{src.name}</div>
                      <div className="text-[11px] text-slate-500 truncate">{src.base_url}</div>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          <div className="flex items-center justify-end pt-2">
            <button type="submit" disabled={launching} className="btn-accent px-5 py-2.5">
              <Play className="h-4 w-4" />
              {launching ? 'Launching Scan...' : 'Launch Strict Scan'}
            </button>
          </div>
        </form>

        {/* Right: Drag & Drop PDF Upload */}
        <div className="lg:col-span-5 card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <FileUp className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Upload Employment News / Official PDF
            </h2>
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            For CAPTCHA-gated e-papers (e.g., <span className="font-mono">eneversion.nic.in</span>)
            or any official notification PDF. Every advertisement inside is extracted, archived, and
            evaluated identically to crawled sites.
          </p>

          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(false)
              const file = e.dataTransfer.files?.[0]
              if (file) handlePdfUpload(file)
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
              dragOver
                ? 'border-indigo-500 bg-indigo-50/70'
                : 'border-slate-300 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) handlePdfUpload(file)
                e.target.value = ''
              }}
            />
            <UploadCloud className="mx-auto h-9 w-9 text-indigo-500 mb-3" />
            <div className="text-sm font-semibold text-slate-900">
              {uploading ? 'Uploading & Scanning PDF...' : 'Drop PDF here or click to browse'}
            </div>
            <div className="mt-1 text-xs text-slate-500">
              Multi-post ads are automatically split &amp; evaluated per post
            </div>
          </div>
        </div>
      </div>

      {/* Live Active Run Progress */}
      {activeRunDetail && (
        <section className="space-y-4">
          <div className="card p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-base font-semibold text-slate-900">
                  Scan #{activeRunDetail.run.id} Live Progress
                </h2>
                <RunStatusBadge status={activeRunDetail.run.status} />
                {isLiveRunning && (
                  <span className="inline-flex items-center gap-1 text-xs text-indigo-600">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    Polling live...
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500">
                Window: {formatDate(activeRunDetail.run.date_from)} →{' '}
                {formatDate(activeRunDetail.run.date_to)} · Started{' '}
                {formatDateTime(activeRunDetail.run.started_at)}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {failedCount > 0 && (
                <button
                  type="button"
                  disabled={retrying}
                  onClick={() => handleRetryFailed(activeRunDetail.run.id)}
                  className="btn-secondary border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
                >
                  <RotateCw className={`h-4 w-4 ${retrying ? 'animate-spin' : ''}`} />
                  Retry {failedCount} Failed Ad{failedCount === 1 ? '' : 's'}
                </button>
              )}
              <Link to={`/coverage?run=${activeRunDetail.run.id}`} className="btn-secondary">
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
                Full Coverage Proof
              </Link>
              <Link to="/" className="btn-primary">
                View Jobs
              </Link>
            </div>
          </div>

          <CoverageTable sourceRuns={activeRunDetail.source_runs} />
        </section>
      )}

      {/* Recent Runs History */}
      {runs.length > 0 && (
        <section className="card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">Recent Scan Runs</h3>
          <div className="divide-y divide-slate-100">
            {runs.slice(0, 8).map((r) => (
              <div
                key={r.id}
                onClick={() => setActiveRunId(r.id)}
                className={`flex flex-wrap items-center justify-between gap-3 py-3 px-2 rounded-lg cursor-pointer transition-colors ${
                  activeRunId === r.id ? 'bg-indigo-50/60' : 'hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center gap-3">
                  <span className="font-mono text-xs font-semibold text-slate-700">#{r.id}</span>
                  <RunStatusBadge status={r.status} />
                  <span className="text-xs text-slate-700">
                    {formatDate(r.date_from)} → {formatDate(r.date_to)}
                  </span>
                </div>
                <div className="flex items-center gap-4 text-xs text-slate-500">
                  <span>{formatDateTime(r.started_at)}</span>
                  <Link
                    to={`/coverage?run=${r.id}`}
                    onClick={(e) => e.stopPropagation()}
                    className="text-indigo-600 font-medium hover:underline"
                  >
                    Ledger →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
