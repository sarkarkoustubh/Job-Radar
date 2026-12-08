import React, { useState } from 'react'
import { AlertCircle, CheckCircle2, FlaskConical, Globe, Plus, X } from 'lucide-react'
import { api } from '../api/client'
import type { SourceItem, SourceTestResult } from '../types/api'

export function AddWebsiteModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  onCreated: (source: SourceItem) => void
}) {
  const [name, setName] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [listingUrl, setListingUrl] = useState('')
  const [itemSelector, setItemSelector] = useState('article, tr, .post')
  const [titleSelector, setTitleSelector] = useState('a, h2, h3')
  const [linkSelector, setLinkSelector] = useState('a')
  const [dateSelector, setDateSelector] = useState('time, .date')
  const [dateFormat, setDateFormat] = useState('%Y-%m-%d')
  const [nextPageSelector, setNextPageSelector] = useState('a.next, a[rel="next"]')
  const [pageUrlTemplate, setPageUrlTemplate] = useState('')

  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<SourceTestResult | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!open) return null

  const buildConfig = () => ({
    listing_url: listingUrl.trim(),
    item_selector: itemSelector.trim(),
    title_selector: titleSelector.trim(),
    link_selector: linkSelector.trim(),
    date_selector: dateSelector.trim() || undefined,
    date_format: dateFormat.trim() || undefined,
    next_page_selector: nextPageSelector.trim() || undefined,
    page_url_template: pageUrlTemplate.trim() || undefined,
  })

  const handleTest = async () => {
    if (!listingUrl.trim() || !itemSelector.trim()) {
      setError('Listing URL and Item CSS Selector are required to test.')
      return
    }
    setError(null)
    setTesting(true)
    setTestResult(null)
    try {
      const res = await api.testSource({
        name: name.trim() || undefined,
        base_url: baseUrl.trim() || undefined,
        ...buildConfig(),
      })
      setTestResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Test preview failed')
    } finally {
      setTesting(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim() || !listingUrl.trim()) {
      setError('Please enter a website name and listing URL.')
      return
    }
    setError(null)
    setSaving(true)
    try {
      const derivedBase =
        baseUrl.trim() ||
        (() => {
          try {
            return new URL(listingUrl.trim()).origin
          } catch {
            return listingUrl.trim()
          }
        })()

      const created = await api.createSource({
        name: name.trim(),
        base_url: derivedBase,
        source_type: 'generic_config',
        enabled: true,
        config: buildConfig(),
      })
      onCreated(created)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save website')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="w-full max-w-2xl rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden my-8">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <Globe className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">Add New Website</h2>
              <p className="text-xs text-slate-500">
                Config-driven connector — add any recruitment page without writing code
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[80vh] overflow-y-auto">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">Website Name *</label>
              <input
                type="text"
                className="input-field"
                placeholder="e.g. CSIR Recruitment Portal"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label-text">Base Domain URL</label>
              <input
                type="url"
                className="input-field"
                placeholder="https://recruitment.csir.res.in"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="label-text">Listing Page URL *</label>
            <input
              type="url"
              className="input-field"
              placeholder="https://example.gov.in/recruitments"
              value={listingUrl}
              onChange={(e) => setListingUrl(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div>
              <label className="label-text">Item CSS Selector *</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={itemSelector}
                onChange={(e) => setItemSelector(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label-text">Title Selector</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={titleSelector}
                onChange={(e) => setTitleSelector(e.target.value)}
              />
            </div>
            <div>
              <label className="label-text">Link Selector</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={linkSelector}
                onChange={(e) => setLinkSelector(e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="label-text">Date Selector (optional)</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={dateSelector}
                onChange={(e) => setDateSelector(e.target.value)}
              />
            </div>
            <div>
              <label className="label-text">Date Format (strftime)</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                placeholder="%d-%m-%Y or %Y-%m-%d"
                value={dateFormat}
                onChange={(e) => setDateFormat(e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="label-text">Next Page Selector (optional)</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                value={nextPageSelector}
                onChange={(e) => setNextPageSelector(e.target.value)}
              />
            </div>
            <div>
              <label className="label-text">Page URL Template (optional)</label>
              <input
                type="text"
                className="input-field font-mono text-xs"
                placeholder="https://example.gov.in/jobs?page={page}"
                value={pageUrlTemplate}
                onChange={(e) => setPageUrlTemplate(e.target.value)}
              />
            </div>
          </div>

          {/* Live Test Preview Result */}
          {testResult && (
            <div
              className={`rounded-xl border p-4 text-xs ${
                testResult.ok
                  ? 'border-emerald-200 bg-emerald-50/60'
                  : 'border-rose-200 bg-rose-50/70'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                  {testResult.ok ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-rose-600" />
                  )}
                  {testResult.ok
                    ? `Preview succeeded — ${testResult.items_found} items detected`
                    : 'Preview returned an issue'}
                </span>
              </div>
              {testResult.error && <p className="text-rose-700 mb-2">{testResult.error}</p>}
              {testResult.sample_items && testResult.sample_items.length > 0 && (
                <ul className="space-y-1.5 mt-2 border-t border-emerald-200/70 pt-2">
                  {testResult.sample_items.slice(0, 5).map((item, idx) => (
                    <li key={idx} className="flex items-center justify-between gap-2 text-slate-700">
                      <span className="truncate font-medium">{item.title}</span>
                      <span className="shrink-0 text-[11px] text-slate-500">
                        {item.listed_date || 'No date'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={handleTest}
              disabled={testing}
              className="btn-secondary"
            >
              <FlaskConical className="h-4 w-4 text-indigo-600" />
              {testing ? 'Testing...' : 'Test Preview'}
            </button>

            <div className="flex items-center gap-2">
              <button type="button" onClick={onClose} className="btn-ghost">
                Cancel
              </button>
              <button type="submit" disabled={saving} className="btn-primary">
                <Plus className="h-4 w-4" />
                {saving ? 'Adding...' : 'Save Website'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  )
}
