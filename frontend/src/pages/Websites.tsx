import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FolderOpen,
  Globe,
  Plus,
  RefreshCw,
} from 'lucide-react'
import { api } from '../api/client'
import type { SourceItem } from '../types/api'
import { AddWebsiteModal } from '../components/AddWebsiteModal'
import { formatDateTime } from '../utils/format'

export function Websites() {
  const [sources, setSources] = useState<SourceItem[]>([])
  const [loading, setLoading] = useState(true)
  const [togglingId, setTogglingId] = useState<number | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadSources = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const list = await api.getSources()
      setSources(list)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load websites')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadSources()
  }, [loadSources])

  const handleToggle = async (src: SourceItem) => {
    setTogglingId(src.id)
    setError(null)
    try {
      const updated = await api.updateSource(src.id, { enabled: !src.enabled })
      setSources((prev) => prev.map((s) => (s.id === src.id ? { ...s, ...updated } : s)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update source')
    } finally {
      setTogglingId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Monitored Websites &amp; Sources
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage the 7 fixed Tier-1 recruitment sources, the local PDF watch-folder, or add new
            websites without coding.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button type="button" onClick={loadSources} className="btn-secondary px-2.5" title="Refresh">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button type="button" onClick={() => setModalOpen(true)} className="btn-accent">
            <Plus className="h-4 w-4" />
            Add New Website
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="card p-5 h-32 animate-pulse bg-slate-100/80" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sources.map((src) => {
            const isWatchFolder = src.key === 'pdf_watch' || src.source_type === 'pdf_watch'
            const isCustom = src.source_type === 'generic_config'
            const hasAlert = Boolean(src.health_alert)

            return (
              <div
                key={src.id}
                className={`card p-5 flex flex-col justify-between gap-4 transition-colors ${
                  !src.enabled ? 'opacity-65 bg-slate-50/70' : ''
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-3 min-w-0">
                    <div
                      className={`mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                        isWatchFolder
                          ? 'bg-amber-50 text-amber-700'
                          : isCustom
                          ? 'bg-indigo-50 text-indigo-600'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {isWatchFolder ? (
                        <FolderOpen className="h-5 w-5" />
                      ) : (
                        <Globe className="h-5 w-5" />
                      )}
                    </div>

                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-slate-900 truncate">
                          {src.name}
                        </h3>
                        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600">
                          {isWatchFolder ? 'Watch Folder' : isCustom ? 'Custom Config' : 'Tier-1'}
                        </span>
                      </div>

                      {src.base_url.startsWith('http') ? (
                        <a
                          href={src.base_url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-1 inline-flex items-center gap-1 text-xs text-slate-500 hover:text-indigo-600 truncate max-w-full"
                        >
                          <span className="truncate">{src.base_url}</span>
                          <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      ) : (
                        <div className="mt-1 text-xs font-mono text-slate-500 truncate">
                          {src.base_url}
                        </div>
                      )}
                      {src.notes && (
                        <p className="mt-1.5 text-xs text-slate-500 line-clamp-2">{src.notes}</p>
                      )}
                    </div>
                  </div>

                  {/* Clean toggle switch */}
                  <button
                    type="button"
                    role="switch"
                    aria-checked={src.enabled}
                    disabled={togglingId === src.id}
                    onClick={() => handleToggle(src)}
                    className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 ${
                      src.enabled ? 'bg-indigo-600' : 'bg-slate-200'
                    }`}
                  >
                    <span
                      className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow transition ${
                        src.enabled ? 'translate-x-5' : 'translate-x-0'
                      }`}
                    />
                  </button>
                </div>

                {/* Health status strip */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 text-xs">
                  {hasAlert ? (
                    <span className="inline-flex items-center gap-1.5 font-medium text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-2 py-0.5">
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                      {src.health_alert}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-emerald-700 font-medium">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      {src.health_status || 'Healthy'}
                    </span>
                  )}

                  <span className="text-slate-400">
                    {src.last_run_at
                      ? `Last scan: ${formatDateTime(src.last_run_at)}`
                      : `Key: ${src.key}`}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}

      <AddWebsiteModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={(created) => setSources((prev) => [...prev, created])}
      />
    </div>
  )
}
