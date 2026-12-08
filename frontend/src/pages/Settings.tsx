import React, { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  FolderOpen,
  KeyRound,
  Save,
  Sparkles,
} from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../context/AppContext'
import type { AppSettings } from '../types/api'

export function Settings() {
  const { refreshHealth } = useApp()

  const [geminiApiKey, setGeminiApiKey] = useState('')
  const [geminiKeySet, setGeminiKeySet] = useState(false)
  const [showKey, setShowKey] = useState(false)
  const [geminiModel, setGeminiModel] = useState('gemini-2.5-flash')
  const [watchFolder, setWatchFolder] = useState('d:\\Downloads')
  const [schedule, setSchedule] = useState<'off' | 'daily' | 'weekly'>('off')
  const [scheduleTime, setScheduleTime] = useState('08:00')
  const [scheduleDay, setScheduleDay] = useState('mon')
  const [lookbackDays, setLookbackDays] = useState(7)

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  useEffect(() => {
    async function load() {
      setLoading(true)
      try {
        const s = await api.getSettings()
        setGeminiKeySet(Boolean(s.gemini_api_key_set || s.gemini_api_key))
        if (s.gemini_model) setGeminiModel(s.gemini_model)
        if (s.pdf_watch_folder) setWatchFolder(s.pdf_watch_folder)
        if (
          s.auto_scan_schedule === 'daily' ||
          s.auto_scan_schedule === 'weekly' ||
          s.auto_scan_schedule === 'off'
        ) {
          setSchedule(s.auto_scan_schedule)
        } else if (s.schedule_enabled === false) {
          setSchedule('off')
        } else if (s.schedule_enabled === true) {
          setSchedule(s.schedule_frequency === 'weekly' ? 'weekly' : 'daily')
        }
        if (s.schedule_time || s.auto_scan_time) {
          setScheduleTime(s.schedule_time || s.auto_scan_time || '08:00')
        }
        if (s.auto_scan_day) setScheduleDay(s.auto_scan_day)
        if (s.auto_scan_lookback_days) setLookbackDays(s.auto_scan_lookback_days)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load settings')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      const payload: Partial<AppSettings> = {
        gemini_model: geminiModel,
        pdf_watch_folder: watchFolder.trim(),
        schedule_enabled: schedule !== 'off',
        schedule_frequency: schedule === 'weekly' ? 'weekly' : 'daily',
        schedule_time: scheduleTime,
        auto_scan_schedule: schedule,
        auto_scan_time: scheduleTime,
        auto_scan_day: scheduleDay,
        auto_scan_lookback_days: lookbackDays,
      }
      if (geminiApiKey.trim()) {
        payload.gemini_api_key = geminiApiKey.trim()
      }
      const updated = await api.updateSettings(payload)
      setGeminiKeySet(Boolean(updated.gemini_api_key_set || geminiApiKey.trim() || geminiKeySet))
      setGeminiApiKey('')
      await refreshHealth()
      setSuccess('Settings saved successfully.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-sm text-slate-500">
          Configure Gemini AI for rich PDF extraction &amp; role guides, your local Employment News
          watch folder, and automatic scheduled scans.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
          <span>{success}</span>
        </div>
      )}

      {loading ? (
        <div className="card p-6 h-64 animate-pulse bg-slate-100/80" />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-6">
          {/* AI Provider Section */}
          <section className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-indigo-600" />
                <h2 className="text-base font-semibold text-slate-900">Gemini AI Configuration</h2>
              </div>
              {geminiKeySet ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  API Key Configured
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                  Rule-Based Fallback Mode
                </span>
              )}
            </div>

            <p className="text-xs text-slate-500 leading-relaxed">
              Without an API key, Job Radar works offline with rule-based extraction. Adding a
              Google AI Studio Gemini key enables vision OCR for scanned PDFs, structured multi-post
              reading, and plain-English AI Role Overviews.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label className="label-text">Gemini API Key</label>
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                  <input
                    type={showKey ? 'text' : 'password'}
                    className="input-field pl-9 pr-10 font-mono text-xs"
                    placeholder={
                      geminiKeySet
                        ? '•••••••••••••••••••• (leave blank to keep existing)'
                        : 'AIzaSy...'
                    }
                    value={geminiApiKey}
                    onChange={(e) => setGeminiApiKey(e.target.value)}
                  />
                  <button
                    type="button"
                    onClick={() => setShowKey((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                    aria-label={showKey ? 'Hide key' : 'Show key'}
                  >
                    {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="label-text">Gemini Model</label>
                <select
                  className="input-field"
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                >
                  <option value="gemini-2.5-flash">gemini-2.5-flash</option>
                  <option value="gemini-2.5-pro">gemini-2.5-pro</option>
                  <option value="gemini-2.0-flash">gemini-2.0-flash</option>
                </select>
              </div>
            </div>
          </section>

          {/* PDF Watch Folder */}
          <section className="card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <FolderOpen className="h-5 w-5 text-amber-600" />
              <h2 className="text-base font-semibold text-slate-900">PDF Watch Folder</h2>
            </div>
            <p className="text-xs text-slate-500">
              Folder scanned automatically for downloaded Employment News e-paper PDFs (
              <span className="font-mono">eneversion.nic.in_epaper_*.pdf</span>) — never bypasses
              CAPTCHA logins.
            </p>
            <div>
              <label className="label-text">Local Folder Path</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={watchFolder}
                onChange={(e) => setWatchFolder(e.target.value)}
                placeholder="d:\Downloads"
              />
            </div>
          </section>

          {/* Auto-Scan Schedule */}
          <section className="card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Clock className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-semibold text-slate-900">Auto-Scan Schedule</h2>
            </div>
            <p className="text-xs text-slate-500">
              Optionally run automatic background scans across all enabled websites.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="label-text">Frequency</label>
                <select
                  className="input-field"
                  value={schedule}
                  onChange={(e) => setSchedule(e.target.value as 'off' | 'daily' | 'weekly')}
                >
                  <option value="off">Manual Only (Off)</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                </select>
              </div>

              {schedule !== 'off' && (
                <div>
                  <label className="label-text">Run Time (24h)</label>
                  <input
                    type="time"
                    className="input-field"
                    value={scheduleTime}
                    onChange={(e) => setScheduleTime(e.target.value)}
                  />
                </div>
              )}

              {schedule === 'weekly' && (
                <div>
                  <label className="label-text">Day of Week</label>
                  <select
                    className="input-field"
                    value={scheduleDay}
                    onChange={(e) => setScheduleDay(e.target.value)}
                  >
                    <option value="mon">Monday</option>
                    <option value="tue">Tuesday</option>
                    <option value="wed">Wednesday</option>
                    <option value="thu">Thursday</option>
                    <option value="fri">Friday</option>
                    <option value="sat">Saturday</option>
                    <option value="sun">Sunday</option>
                  </select>
                </div>
              )}

              {schedule !== 'off' && (
                <div>
                  <label className="label-text">Lookback Window (Days)</label>
                  <input
                    type="number"
                    min={1}
                    max={30}
                    className="input-field"
                    value={lookbackDays}
                    onChange={(e) => setLookbackDays(Number(e.target.value) || 7)}
                  />
                </div>
              )}
            </div>
          </section>

          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="btn-accent px-6 py-2.5">
              <Save className="h-4 w-4" />
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
