import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  Briefcase,
  Filter,
  RefreshCw,
  ScanSearch,
  Search,
  Sparkles,
  User,
} from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../context/AppContext'
import type {
  JobCounts,
  JobListItem,
  JobsTab,
  ManualFilterOverrides,
  MatchMode,
  SourceItem,
} from '../types/api'
import { JobCard } from '../components/JobCard'
import { FilterDrawer } from '../components/FilterDrawer'
import { EmptyState } from '../components/EmptyState'

const MODE_OPTIONS: Array<{ value: MatchMode; label: string; short: string }> = [
  { value: 'cv_only', label: 'CV Only', short: 'CV Only' },
  { value: 'manual_only', label: 'Manual Filters', short: 'Manual Filters' },
  { value: 'hybrid', label: 'Hybrid: CV + Filters', short: 'Hybrid' },
]

const EMPTY_COUNTS: JobCounts = {
  eligible: 0,
  needs_check: 0,
  all: 0,
  saved: 0,
  failed_ads: 0,
}

function buildFiltersFromProfile(profile: ReturnType<typeof useApp>['activeProfile']): ManualFilterOverrides {
  return {
    degrees: profile?.who_i_am?.degrees ?? ['B.Sc.', 'M.Sc.'],
    subjects: profile?.who_i_am?.subjects ?? ['Mathematics'],
    marks_percent: profile?.who_i_am?.marks_percent ?? 65,
    exams: profile?.who_i_am?.exams ?? ['NET', 'GATE'],
    has_phd: profile?.who_i_am?.has_phd ?? false,
    experience_years: profile?.who_i_am?.experience_years ?? 0,
    age_years: profile?.who_i_am?.age_years ?? 25,
    category: profile?.who_i_am?.category ?? 'UR',
    is_pwbd: profile?.who_i_am?.is_pwbd ?? false,
    job_types: profile?.what_i_want?.job_types ?? [],
    preferred_states: profile?.what_i_want?.preferred_states ?? [],
    min_pay_level: profile?.what_i_want?.min_pay_level ?? null,
    keywords: profile?.what_i_want?.keywords ?? [],
    source_id: null,
  }
}

export function JobsList() {
  const {
    profiles,
    activeProfile,
    activeProfileId,
    matchMode,
    setActiveProfileId,
    setMatchMode,
    backendOffline,
  } = useApp()

  const [tab, setTab] = useState<JobsTab>('eligible')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [filters, setFilters] = useState<ManualFilterOverrides>(() =>
    buildFiltersFromProfile(activeProfile)
  )
  const [filtersDirty, setFiltersDirty] = useState(false)

  const [sources, setSources] = useState<SourceItem[]>([])
  const [items, setItems] = useState<JobListItem[]>([])
  const [counts, setCounts] = useState<JobCounts>(EMPTY_COUNTS)
  const [loading, setLoading] = useState(true)
  const [evaluating, setEvaluating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search.trim()), 250)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    if (activeProfile && !filtersDirty) {
      setFilters(buildFiltersFromProfile(activeProfile))
    }
  }, [activeProfile, filtersDirty])

  useEffect(() => {
    api
      .getSources()
      .then(setSources)
      .catch(() => {})
  }, [])

  const fetchJobs = useCallback(
    async (usePreview = false) => {
      setError(null)
      if (usePreview) {
        setEvaluating(true)
      } else {
        setLoading(true)
      }
      try {
        let res
        if (usePreview || (filtersDirty && matchMode !== 'cv_only')) {
          res = await api.evaluatePreview({
            profile_id: activeProfileId,
            mode: matchMode,
            who_i_am: {
              degrees: filters.degrees,
              highest_degree: filters.degrees[filters.degrees.length - 1] || '',
              subjects: filters.subjects,
              marks_percent: filters.marks_percent,
              exams: filters.exams,
              has_phd: filters.has_phd,
              experience_years: filters.experience_years ?? 0,
              age_years: filters.age_years,
              category: filters.category,
              is_pwbd: filters.is_pwbd,
            },
            what_i_want: {
              job_types: filters.job_types,
              preferred_states: filters.preferred_states,
              min_pay_level: filters.min_pay_level,
              keywords: filters.keywords,
            },
            tab,
            q: debouncedSearch || undefined,
            source_id: filters.source_id,
          })
        } else {
          res = await api.getJobs({
            tab,
            profile_id: activeProfileId,
            mode: matchMode,
            q: debouncedSearch || undefined,
            source_id: filters.source_id,
          })
        }
        setItems(res.items || [])
        setCounts(res.counts || EMPTY_COUNTS)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load jobs')
      } finally {
        setLoading(false)
        setEvaluating(false)
      }
    },
    [activeProfileId, matchMode, tab, debouncedSearch, filters, filtersDirty]
  )

  useEffect(() => {
    fetchJobs(false)
  }, [fetchJobs])

  const handleApplyFilters = () => {
    setFiltersDirty(true)
    fetchJobs(true)
  }

  const handleResetFilters = () => {
    setFilters(buildFiltersFromProfile(activeProfile))
    setFiltersDirty(false)
  }

  const tabs: Array<{ key: JobsTab; label: string; count: number }> = [
    { key: 'eligible', label: 'Eligible', count: counts.eligible },
    { key: 'needs_check', label: 'Needs Check', count: counts.needs_check },
    { key: 'all', label: 'All Scanned', count: counts.all },
    { key: 'saved', label: 'Saved / Applied', count: counts.saved },
  ]

  return (
    <div className="space-y-5">
      {/* Top calm control bar */}
      <div className="flex flex-col gap-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              Verified Opportunities
            </h1>
            <p className="mt-0.5 text-sm text-slate-500">
              Every official advertisement read and verified against your criteria. Click any job
              for full facts, AI role guide, and PDF proof.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Matching Mode Switcher */}
            <div
              className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-card"
              role="group"
              aria-label="Matching mode"
            >
              {MODE_OPTIONS.map((opt) => {
                const active = matchMode === opt.value
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => {
                      setMatchMode(opt.value)
                      if (opt.value === 'manual_only') setDrawerOpen(true)
                    }}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? 'bg-slate-900 text-white shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {opt.label}
                  </button>
                )
              })}
            </div>

            {/* Active Profile Selector */}
            {profiles.length > 0 && (
              <div className="relative flex items-center">
                <User className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-slate-400" />
                <select
                  aria-label="Active profile"
                  value={activeProfileId ?? ''}
                  onChange={(e) => {
                    setFiltersDirty(false)
                    setActiveProfileId(Number(e.target.value))
                  }}
                  className="rounded-xl border border-slate-200 bg-white pl-8 pr-8 py-2 text-xs font-medium text-slate-700 shadow-card focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                >
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
        </div>

        {/* Search + Filter Drawer Trigger + Tabs */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-1 overflow-x-auto pb-1 md:pb-0">
            {tabs.map((t) => {
              const active = tab === t.key
              return (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => setTab(t.key)}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium whitespace-nowrap transition-colors ${
                    active
                      ? 'bg-white text-slate-900 border border-slate-200 shadow-card'
                      : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900'
                  }`}
                >
                  <span>{t.label}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                      active
                        ? t.key === 'eligible'
                          ? 'bg-emerald-100 text-emerald-800'
                          : t.key === 'needs_check'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-800'
                        : 'bg-slate-200/70 text-slate-600'
                    }`}
                  >
                    {t.count}
                  </span>
                </button>
              )
            })}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative flex-1 md:w-64">
              <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search title, org, advt..."
                className="input-field pl-9 py-2"
              />
            </div>

            <button
              type="button"
              onClick={() => setDrawerOpen((v) => !v)}
              className={`btn-secondary shrink-0 ${
                drawerOpen || filtersDirty ? 'border-indigo-300 bg-indigo-50/70 text-indigo-700' : ''
              }`}
            >
              <Filter className="h-4 w-4" />
              <span>Filters</span>
              {filtersDirty && (
                <span className="h-2 w-2 rounded-full bg-indigo-600" aria-hidden="true" />
              )}
            </button>

            <button
              type="button"
              onClick={() => fetchJobs(false)}
              className="btn-secondary px-2.5"
              title="Refresh list"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </div>

      {/* Collapsible Filter Drawer */}
      <FilterDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        filters={filters}
        sources={sources}
        onChange={(next) => {
          setFilters(next)
          setFiltersDirty(true)
        }}
        onApply={handleApplyFilters}
        onReset={handleResetFilters}
        applying={evaluating}
      />

      {/* Alert strip if there are failed ads in the ledger */}
      {counts.failed_ads > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
            <span>
              <strong>{counts.failed_ads}</strong> scanned advertisement
              {counts.failed_ads === 1 ? '' : 's'} could not be fully verified yet (shown explicitly
              so nothing is ever skipped silently).
            </span>
          </div>
          <Link
            to="/coverage"
            className="font-semibold text-amber-900 underline underline-offset-2 hover:text-amber-700"
          >
            Inspect &amp; Retry in Coverage Proof →
          </Link>
        </div>
      )}

      {/* Error banner */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {backendOffline
            ? 'Cannot reach the Job Radar backend API at http://127.0.0.1:8000. Start the FastAPI server and refresh.'
            : error}
        </div>
      )}

      {/* Active live filter notice */}
      {filtersDirty && matchMode !== 'cv_only' && (
        <div className="flex items-center justify-between rounded-lg border border-indigo-200 bg-indigo-50/60 px-3.5 py-2 text-xs text-indigo-800">
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5" />
            Showing live preview using your active filter overrides ({matchMode.replace('_', ' ')}).
          </span>
          <button
            type="button"
            onClick={handleResetFilters}
            className="font-semibold hover:underline"
          >
            Reset to saved profile
          </button>
        </div>
      )}

      {/* Job Cards */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="card p-5 animate-pulse">
              <div className="h-5 w-1/3 rounded bg-slate-200" />
              <div className="mt-2 h-4 w-1/4 rounded bg-slate-100" />
              <div className="mt-4 flex gap-2">
                <div className="h-6 w-24 rounded bg-slate-100" />
                <div className="h-6 w-32 rounded bg-slate-100" />
                <div className="h-6 w-24 rounded bg-slate-100 ml-auto" />
              </div>
            </div>
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title={
            counts.all === 0
              ? 'No advertisements scanned yet'
              : `No jobs in "${tabs.find((t) => t.key === tab)?.label}"`
          }
          description={
            counts.all === 0
              ? 'Run a date-range scan across recruitment websites or upload an Employment News PDF to start verifying official notifications.'
              : 'Try switching tabs, adjusting your matching mode, or broadening your eligibility filters.'
          }
          action={
            counts.all === 0 ? (
              <Link to="/scan" className="btn-accent">
                <ScanSearch className="h-4 w-4" />
                Start a Scan or Upload PDF
              </Link>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setTab('all')
                  setSearch('')
                }}
                className="btn-secondary"
              >
                View All Scanned Jobs
              </button>
            )
          }
        />
      ) : (
        <div className="space-y-3">
          {items.map((job) => (
            <JobCard key={job.id} job={job} />
          ))}
        </div>
      )}
    </div>
  )
}
