import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  Bell,
  BellRing,
  Building2,
  CalendarClock,
  Globe2,
  Landmark,
  Link2,
  Loader2,
  MapPin,
  Plus,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react'
import { api, ApiError } from '../api/client'
import type { Company, JobAlert, JobSearchRequest, JobSearchResponse, JobSummary, SortOrder } from '../types/api'
import { ALERTS_CHANGED } from '../components/Layout'
import { CompanyPicker } from '../components/jobs/CompanyPicker'
import { JobDetailPanel } from '../components/jobs/JobDetailPanel'
import { postedLabel } from '../components/jobs/format'
import { CompanyLogo } from '../components/jobs/CompanyLogo'
import { MatchRing } from '../components/jobs/Match'
import { activeFilterCount, DEFAULT_FILTERS, FilterPanel, type JobFilters } from '../components/jobs/Filters'
import { EligibilityPill, VerifyBadge } from '../components/jobs/Official'
import { AllSitesPanel } from '../components/jobs/AllSites'

const POLL_MS = 8000
const MAX_POLLS = 45 // about six minutes of checking official websites in the background

const PAGE_SIZE = 30
const SUGGESTED = ['Amazon', 'Accenture', 'Groww', 'CRED', 'Freshworks', 'Paytm', 'Meesho', 'Sarvam AI']
const GOV_INDUSTRIES = ['Government jobs', 'Academic & research']
type SearchOpts = { refresh?: boolean; offset?: number; keywords?: string; location?: string; alertId?: number | null }

function filtersFrom(search: JobSearchRequest): JobFilters {
  const f = { ...DEFAULT_FILTERS }
  for (const key of Object.keys(DEFAULT_FILTERS) as (keyof JobFilters)[]) {
    const v = search[key as keyof JobSearchRequest]
    if (v !== undefined && v !== null) (f as Record<string, unknown>)[key] = v
  }
  return f
}

function applyByLabel(applyBy: string): { text: string; urgent: boolean } {
  const days = Math.round((new Date(applyBy + 'T23:59:59').getTime() - Date.now()) / 86400000)
  const date = new Date(applyBy + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  if (days <= 0) return { text: 'Last day to apply', urgent: true }
  if (days <= 3) return { text: `Apply by ${date} (${days} ${days === 1 ? 'day' : 'days'} left)`, urgent: true }
  return { text: `Apply by ${date}`, urgent: false }
}

const JOB_TYPE_LABELS: Record<string, string> = {
  'full-time': 'Full-time',
  'part-time': 'Part-time',
  internship: 'Internship',
  contract: 'Contract',
}

export function JobsPage() {
  const [companies, setCompanies] = useState<Company[] | null>(null)
  const [suggested, setSuggested] = useState<Company[]>([])
  const [pickerOpen, setPickerOpen] = useState(false)
  const [jobBoards, setJobBoards] = useState(false)

  const [keywords, setKeywords] = useState('')
  const [location, setLocation] = useState('')
  const [filters, setFilters] = useState<JobFilters>(DEFAULT_FILTERS)
  const [result, setResult] = useState<JobSearchResponse | null>(null)
  const [searching, setSearching] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [openJob, setOpenJob] = useState<JobSummary | null>(null)
  const [showFilters, setShowFilters] = useState(false)
  const [govSources, setGovSources] = useState<Company[]>([])
  const [alerts, setAlerts] = useState<JobAlert[]>([])
  const [activeAlert, setActiveAlert] = useState<JobAlert | null>(null)
  const [alertNote, setAlertNote] = useState<string | null>(null)
  const sortTouched = useRef(false)
  const searchId = useRef(0)
  const polls = useRef(0)
  const [sitesKey, setSitesKey] = useState(0)

  const request = useCallback(
    (f: JobFilters, extra: SearchOpts = {}): JobSearchRequest => ({
      keywords: extra.keywords ?? keywords,
      location: extra.location ?? location,
      alertId: extra.alertId === undefined ? activeAlert?.id ?? null : extra.alertId,
      remoteOnly: f.remoteOnly,
      includeJobBoards: f.includeJobBoards,
      jobTypes: f.jobTypes,
      experience: f.experience,
      postedWithinDays: f.postedWithinDays,
      salaryOnly: f.salaryOnly,
      industries: f.industries,
      onlyCompanyIds: f.onlyCompanyIds,
      minMatch: f.minMatch,
      sort: f.sort,
      allSites: f.allSites,
      verification: f.verification,
      eligibility: f.eligibility,
      postedFrom: f.postedFrom,
      postedTo: f.postedTo,
      limit: PAGE_SIZE,
      offset: extra.offset ?? 0,
      refresh: extra.refresh,
    }),
    [keywords, location, activeAlert],
  )

  const runSearch = useCallback(
    async (f: JobFilters = filters, opts: SearchOpts = {}) => {
      const id = ++searchId.current
      polls.current = 0
      setSearching(true)
      setError(null)
      try {
        const res = await api.searchJobs(request(f, opts))
        if (id !== searchId.current) return // a newer search has started
        setResult(res)
        // once the profile is filled, show the best matches first (unless the user picked a sort order)
        if (res.profileReady && !sortTouched.current && f.sort === 'relevance' && !keywords.trim()) {
          sortTouched.current = true
          const next = { ...f, sort: 'match' as SortOrder }
          setFilters(next)
          setResult(await api.searchJobs(request(next, { ...opts, refresh: false })))
        }
        setCompanies(await api.selectedCompanies())
        setSitesKey((k) => k + 1)
      } catch (e) {
        if (id === searchId.current) setError(e instanceof ApiError ? e.detail : 'The search failed. Please try again.')
      } finally {
        if (id === searchId.current) setSearching(false)
      }
    },
    [filters, request, keywords],
  )

  useEffect(() => {
    api.jobsMeta().then((m) => setJobBoards(m.jobBoards)).catch(() => setJobBoards(false))
    api
      .selectedCompanies()
      .then((list) => {
        setCompanies(list)
        runSearch() // every job site is searched by default, so there is always something to show
      })
      .catch(() => setCompanies([]))
    api
      .listCompanies('', 200)
      .then((all) => {
        setSuggested(SUGGESTED.map((n) => all.find((c) => c.name === n)).filter(Boolean) as Company[])
        setGovSources(all.filter((c) => GOV_INDUSTRIES.includes(c.industry ?? '')))
      })
      .catch(() => setSuggested([]))
    api.listAlerts().then(setAlerts).catch(() => setAlerts([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // jobs found on third-party sites are checked on the official website in the background: refresh the
  // list quietly while that is going on, so confirmed jobs appear as they are found
  useEffect(() => {
    if (!result || result.checking.pending === 0 || searching || loadingMore || polls.current >= MAX_POLLS) return
    const id = searchId.current
    const t = window.setTimeout(async () => {
      polls.current += 1
      try {
        const res = await api.searchJobs({
          ...request(filters, { offset: 0 }),
          limit: Math.max(PAGE_SIZE, result.jobs.length),
          refresh: false,
        })
        if (id === searchId.current) setResult(res)
      } catch {
        /* the next poll tries again */
      }
    }, POLL_MS)
    return () => window.clearTimeout(t)
  }, [result, searching, loadingMore, filters, request])

  function changeFilters(f: JobFilters) {
    if (f.sort !== filters.sort) sortTouched.current = true
    setFilters(f)
    runSearch(f)
  }

  async function loadMore() {
    if (!result) return
    setLoadingMore(true)
    try {
      const more = await api.searchJobs(request(filters, { offset: result.jobs.length }))
      setResult({ ...more, jobs: [...result.jobs, ...more.jobs] })
    } catch {
      setError('Could not load more jobs.')
    } finally {
      setLoadingMore(false)
    }
  }

  async function removeCompany(id: number) {
    await api.removeCompany(id).catch(() => null)
    const list = companies?.filter((c) => c.id !== id) ?? []
    setCompanies(list)
    if (list.length || filters.allSites) runSearch()
    else setResult(null)
  }

  async function reloadAlerts() {
    setAlerts(await api.listAlerts().catch(() => alerts))
    window.dispatchEvent(new Event(ALERTS_CHANGED))
  }

  async function saveAlert() {
    try {
      const a = await api.createAlert({ ...request(filters, { alertId: null }), limit: undefined, offset: undefined })
      setAlertNote(`Alert saved: "${a.name}". New jobs that match it will show up here and on Find Jobs.`)
      await reloadAlerts()
      if ('Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission().catch(() => null)
      }
    } catch (e) {
      setAlertNote(e instanceof ApiError ? e.detail : 'Could not save this alert.')
    }
  }

  function openAlert(a: JobAlert) {
    const f = filtersFrom(a.search)
    sortTouched.current = true
    setKeywords(a.search.keywords ?? '')
    setLocation(a.search.location ?? '')
    setFilters(f)
    setActiveAlert(a)
    setAlertNote(null)
    runSearch(f, { keywords: a.search.keywords ?? '', location: a.search.location ?? '', alertId: a.id })
  }

  function leaveAlert() {
    setActiveAlert(null)
    runSearch(filters, { alertId: null })
  }

  async function markAlertSeen(a: JobAlert) {
    await api.markAlertSeen(a.id).catch(() => null)
    await reloadAlerts()
    leaveAlert()
  }

  async function removeAlert(a: JobAlert) {
    await api.deleteAlert(a.id).catch(() => null)
    if (activeAlert?.id === a.id) leaveAlert()
    await reloadAlerts()
  }

  async function addSuggested(c: Company) {
    setCompanies(await api.addCompanies([c.id]))
    runSearch()
  }

  const failed = result?.sources.filter((s) => !s.ok) ?? []
  // every job site is searched unless the user turned that off: then only the chosen companies are
  const hasCompanies = Boolean(companies?.length) || filters.allSites
  const nFilters = activeFilterCount(filters)
  const pending = result?.checking.pending ?? 0

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Find jobs</h1>
        <p className="mt-1 text-sm text-slate-600">
          Current openings from every job site and the companies you choose. Each job is checked against its official
          advertisement on the hiring organisation's own website, shown once, and checked against your profile.
        </p>
      </div>

      <CompaniesCard
        companies={companies}
        onOpenPicker={() => setPickerOpen(true)}
        onRemove={removeCompany}
        onCustomAdded={(c) => {
          setCompanies((prev) => [...(prev ?? []).filter((x) => x.id !== c.id), c].sort((a, b) => a.name.localeCompare(b.name)))
          runSearch()
        }}
      />

      {companies !== null && !hasCompanies && (
        <div className="card p-6 text-center">
          <Building2 className="mx-auto h-8 w-8 text-slate-300" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">Choose the companies you want to work for</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
            Add companies from our list or paste any company's careers page. We then gather their open jobs for you.
          </p>
          {suggested.length > 0 && (
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {suggested.map((c) => (
                <button key={c.id} type="button" className="btn-secondary py-1.5" onClick={() => addSuggested(c)}>
                  <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
                  {c.name}
                </button>
              ))}
            </div>
          )}
          {govSources.length > 0 && (
            <div className="mt-5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Government and academic jobs</p>
              <div className="mt-2 flex flex-wrap justify-center gap-2">
                {govSources.map((c) => (
                  <button key={c.id} type="button" className="btn-secondary py-1.5" onClick={() => addSuggested(c)}>
                    <Landmark className="h-4 w-4 text-slate-500" />
                    {c.name}
                  </button>
                ))}
              </div>
            </div>
          )}
          <button type="button" className="btn-accent mt-4" onClick={() => setPickerOpen(true)}>
            Browse all companies
          </button>
        </div>
      )}

      {hasCompanies && (
        <form
          className="card p-3"
          onSubmit={(e) => {
            e.preventDefault()
            setActiveAlert(null) // a new search shows all jobs, not just an alert's new ones
            runSearch(filters, { alertId: null })
          }}
        >
          <div className="grid gap-2 sm:grid-cols-[1.3fr_1fr_auto]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="input-field pl-9"
                placeholder="Job title, skill or keyword"
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
              />
            </div>
            <div className="relative">
              <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="input-field pl-9"
                placeholder="City, state or country"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
              />
            </div>
            <button type="submit" className="btn-accent" disabled={searching}>
              {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Search
            </button>
          </div>
        </form>
      )}

      {result && !result.profileReady && hasCompanies && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-sm text-indigo-900">
          <Sparkles className="h-4 w-4 shrink-0 text-indigo-600" />
          <span className="flex-1">Fill in your profile to see how well each job matches you, and what you are missing.</span>
          <Link to="/profile" className="btn-accent py-1.5">
            Set up my profile
          </Link>
        </div>
      )}

      {hasCompanies && alerts.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Bell className="h-3.5 w-3.5" /> Your alerts
          </span>
          {alerts.map((a) => (
            <span
              key={a.id}
              className={`inline-flex items-center rounded-full border text-sm ${
                activeAlert?.id === a.id ? 'border-indigo-300 bg-indigo-50' : 'border-slate-200 bg-white'
              }`}
            >
              <button
                type="button"
                className="inline-flex items-center gap-1.5 py-1 pl-3 pr-1 text-slate-700 hover:text-slate-900"
                onClick={() => openAlert(a)}
                title="Show the new jobs for this alert"
              >
                {a.name}
                {a.newCount > 0 && (
                  <span className="rounded-full bg-rose-500 px-1.5 text-[11px] font-semibold leading-[18px] text-white">
                    {a.newCount} new
                  </span>
                )}
              </button>
              <button
                type="button"
                className="mr-1 rounded-full p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                onClick={() => removeAlert(a)}
                aria-label={`Delete alert ${a.name}`}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </span>
          ))}
        </div>
      )}

      {activeAlert && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-sm text-indigo-900">
          <BellRing className="h-4 w-4 shrink-0 text-indigo-600" />
          <span className="flex-1">
            New jobs for <span className="font-semibold">{activeAlert.name}</span> since you last looked.
          </span>
          <button type="button" className="btn-secondary py-1.5" onClick={() => markAlertSeen(activeAlert)}>
            Mark all as seen
          </button>
          <button type="button" className="btn-ghost py-1.5" onClick={leaveAlert}>
            Show all jobs
          </button>
        </div>
      )}

      {alertNote && (
        <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-700">
          <Bell className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
          <span className="flex-1">{alertNote}</span>
          <button type="button" className="text-slate-400 hover:text-slate-700" onClick={() => setAlertNote(null)} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800" role="alert">
          {error}
        </div>
      )}

      {hasCompanies && searching && !result && (
        <div className="card flex items-center justify-center gap-2 p-10 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin" />
          {filters.allSites
            ? 'Gathering jobs from every job site and official notice board… the first search can take a minute.'
            : `Gathering jobs from ${companies?.length} ${companies?.length === 1 ? 'company' : 'companies'}… the first search can take a little while.`}
        </div>
      )}

      {hasCompanies && <AllSitesPanel keywords={keywords} location={location} refreshKey={sitesKey} />}

      {result && pending > 0 && (
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700">
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-indigo-600" />
          <span className="flex-1">
            Checking {pending} more {pending === 1 ? 'job' : 'jobs'} on the hiring organisations' own websites. Confirmed jobs
            appear here as they are found.
          </span>
        </div>
      )}

      {result && hasCompanies && (
        <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
          <aside className={`${showFilters ? 'block' : 'hidden'} lg:block`}>
            <div className="card p-4 lg:sticky lg:top-6">
              <FilterPanel
                filters={filters}
                facets={result.facets}
                profileReady={result.profileReady}
                jobBoards={jobBoards}
                onChange={changeFilters}
              />
            </div>
          </aside>

          <section className={searching ? 'opacity-60 transition-opacity' : ''}>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-medium text-slate-700">
                {result.total} {result.total === 1 ? 'job' : 'jobs'}
                {nFilters > 0 && <span className="text-slate-500"> · {nFilters} filter{nFilters > 1 ? 's' : ''} on</span>}
              </h2>
              <button
                type="button"
                className="btn-secondary py-1 text-xs lg:hidden"
                onClick={() => setShowFilters((v) => !v)}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Filters
              </button>
              <div className="ml-auto flex items-center gap-3">
                {!activeAlert && (
                  <button
                    type="button"
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-700 hover:text-indigo-900"
                    onClick={saveAlert}
                    title="Save this search and get told about new jobs that match it"
                  >
                    <Bell className="h-3.5 w-3.5" />
                    Get alerts for this search
                  </button>
                )}
                <button
                  type="button"
                  className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-800 disabled:opacity-50"
                  onClick={() => runSearch(filters, { refresh: true })}
                  disabled={searching}
                  title="Fetch the latest jobs from every company now"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${searching ? 'animate-spin' : ''}`} />
                  Check for new jobs
                </button>
                <label className="flex items-center gap-1.5 text-xs text-slate-500">
                  Sort
                  <select
                    className="rounded-lg border border-slate-200 bg-white py-1 pl-2 pr-7 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                    value={filters.sort}
                    onChange={(e) => changeFilters({ ...filters, sort: e.target.value as SortOrder })}
                  >
                    {result.profileReady && <option value="match">Best match</option>}
                    <option value="relevance">Most relevant</option>
                    <option value="newest">Newest</option>
                  </select>
                </label>
              </div>
            </div>

            {failed.length > 0 && (
              <details className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
                <summary className="cursor-pointer">
                  <AlertTriangle className="mr-1 inline h-3.5 w-3.5" />
                  {failed.length} {failed.length === 1 ? 'site' : 'sites'} could not be read right now; showing saved jobs
                </summary>
                <ul className="mt-1 space-y-0.5 text-slate-700">
                  {failed.map((s) => (
                    <li key={s.name}>
                      <span className="font-medium">{s.name}:</span> {s.message}
                    </li>
                  ))}
                </ul>
              </details>
            )}

            {result.jobs.length === 0 ? (
              <div className="card p-8 text-center text-sm text-slate-600">
                {activeAlert
                  ? 'No new jobs for this alert yet. We check again every hour while Job Radar is open.'
                  : pending > 0 && filters.verification === 'verified'
                    ? 'No confirmed jobs yet. The jobs found are still being checked on the official websites.'
                    : 'No jobs match this search. Try fewer keywords or filters, another location, or add more companies.'}
              </div>
            ) : (
              <ul className="space-y-2.5">
                {result.jobs.map((job) => (
                  <li key={job.id}>
                    <JobCard job={job} onOpen={() => setOpenJob(job)} />
                  </li>
                ))}
              </ul>
            )}

            {result.jobs.length < result.total && (
              <div className="mt-4 text-center">
                <button type="button" className="btn-secondary" onClick={loadMore} disabled={loadingMore}>
                  {loadingMore && <Loader2 className="h-4 w-4 animate-spin" />}
                  Show more jobs ({result.total - result.jobs.length} more)
                </button>
              </div>
            )}
          </section>
        </div>
      )}

      <CompanyPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        onAdded={(list) => {
          setCompanies(list)
          runSearch()
        }}
      />
      <JobDetailPanel job={openJob} onClose={() => setOpenJob(null)} />
    </div>
  )
}

function JobCard({ job, onOpen }: { job: JobSummary; onOpen: () => void }) {
  const tags = [job.jobType ? JOB_TYPE_LABELS[job.jobType] : job.employmentType, postedLabel(job.postedAt)].filter(Boolean)
  const m = job.match
  return (
    <button
      type="button"
      onClick={onOpen}
      className="card group block w-full p-4 text-left transition-all hover:border-indigo-300 hover:shadow-card-hover focus:outline-none focus:ring-2 focus:ring-indigo-400"
    >
      <div className="flex items-start gap-3">
        <CompanyLogo name={job.company} logoUrl={job.logoUrl} size="md" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start gap-2">
            <h3 className="flex-1 text-[15px] font-semibold leading-snug text-slate-900 group-hover:text-indigo-700">{job.title}</h3>
            <EligibilityPill result={job.eligibility} />
          </div>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-sm text-slate-600">
            <span className="font-medium text-slate-700">{job.company}</span>
            {job.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {job.location.length > 60 ? `${job.location.slice(0, 60)}…` : job.location}
              </span>
            )}
            {job.isRemote && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                <Globe2 className="h-3 w-3" /> Remote
              </span>
            )}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <VerifyBadge job={job} />
            {job.eligibility && job.eligibility.status !== 'pending' && job.eligibility.summary && (
              <span className="line-clamp-1 text-xs text-slate-500">{job.eligibility.summary}</span>
            )}
          </div>

          {m && (m.matchedSkills.length > 0 || m.missingSkills.length > 0) ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {m.matchedSkills.slice(0, 4).map((s) => (
                <span key={s} className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                  ✓ {s}
                </span>
              ))}
              {m.missingSkills.slice(0, 3).map((s) => (
                <span key={s} className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                  {s}
                </span>
              ))}
            </div>
          ) : (
            job.snippet && <p className="mt-2 line-clamp-2 text-sm text-slate-500">{job.snippet}</p>
          )}

          <p className="mt-2 flex flex-wrap gap-x-3 text-xs text-slate-500">
            {tags.map((t) => (
              <span key={t}>{t}</span>
            ))}
            {job.experienceRange && <span>{job.experienceRange === '0-1' ? 'Fresher' : `${job.experienceRange} yrs`}</span>}
            {job.salary && <span className="font-medium text-slate-700">{job.salary}</span>}
            {job.applyBy &&
              (() => {
                const a = applyByLabel(job.applyBy)
                return (
                  <span className={`inline-flex items-center gap-1 ${a.urgent ? 'font-medium text-rose-700' : 'text-slate-600'}`}>
                    <CalendarClock className="h-3.5 w-3.5" />
                    {a.text}
                  </span>
                )
              })()}
            <span className="ml-auto text-slate-400">
              {job.source}
              {job.alsoOn.length > 0 && ` · also on ${job.alsoOn.length} other ${job.alsoOn.length === 1 ? 'site' : 'sites'}`}
            </span>
          </p>
        </div>
        {m && <MatchRing match={m} />}
      </div>
    </button>
  )
}

function CompaniesCard({
  companies,
  onOpenPicker,
  onRemove,
  onCustomAdded,
}: {
  companies: Company[] | null
  onOpenPicker: () => void
  onRemove: (id: number) => void
  onCustomAdded: (c: Company) => void
}) {
  const [showCustom, setShowCustom] = useState(false)
  const [url, setUrl] = useState('')
  const [name, setName] = useState('')
  const [adding, setAdding] = useState(false)
  const [message, setMessage] = useState<{ kind: 'ok' | 'warn' | 'error'; text: string } | null>(null)

  async function addCustom(e: React.FormEvent) {
    e.preventDefault()
    if (!url.trim()) return
    setAdding(true)
    setMessage(null)
    try {
      const res = await api.addCustomCompany(url.trim(), name.trim() || undefined)
      const c = res.company
      if (c.status === 'error') {
        setMessage({ kind: 'warn', text: `${c.name} was added, but: ${c.statusMessage}` })
      } else {
        setMessage({ kind: 'ok', text: `${c.name} added: ${c.jobCount} open ${c.jobCount === 1 ? 'job' : 'jobs'} found.` })
        setUrl('')
        setName('')
      }
      onCustomAdded(c)
    } catch (err) {
      setMessage({ kind: 'error', text: err instanceof ApiError ? err.detail : 'Could not add this careers page.' })
    } finally {
      setAdding(false)
    }
  }

  return (
    <div className="card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-slate-900">
          Your companies {companies?.length ? <span className="font-normal text-slate-500">({companies.length})</span> : null}
        </h2>
        <div className="flex gap-2">
          <button type="button" className="btn-secondary py-1.5" onClick={() => setShowCustom((v) => !v)}>
            <Link2 className="h-4 w-4" />
            Add careers page
          </button>
          <button type="button" className="btn-primary py-1.5" onClick={onOpenPicker}>
            <Plus className="h-4 w-4" />
            Add companies
          </button>
        </div>
      </div>

      {companies === null ? (
        <div className="mt-3 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading…
        </div>
      ) : companies.length > 0 ? (
        <ul className="mt-3 flex flex-wrap gap-2">
          {companies.map((c) => (
            <li
              key={c.id}
              className={`inline-flex items-center gap-1.5 rounded-full border py-1 pl-1 pr-1 text-sm ${
                c.status === 'error' ? 'border-amber-200 bg-amber-50 text-amber-900' : 'border-slate-200 bg-slate-50 text-slate-700'
              }`}
              title={c.status === 'error' ? c.statusMessage ?? '' : `${c.jobCount} open jobs · ${c.platform}`}
            >
              <CompanyLogo name={c.name} logoUrl={c.logoUrl} size="xs" />
              {c.status === 'error' && <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />}
              <span className="font-medium">{c.name}</span>
              {c.status === 'ok' && <span className="text-xs text-slate-500">{c.jobCount}</span>}
              <button
                type="button"
                className="ml-0.5 rounded-full p-1 text-slate-400 hover:bg-white hover:text-slate-700"
                onClick={() => onRemove(c.id)}
                aria-label={`Remove ${c.name}`}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      {showCustom && (
        <form onSubmit={addCustom} className="mt-4 rounded-lg border border-slate-200 bg-slate-50/60 p-3">
          <p className="mb-2 text-xs text-slate-600">
            Paste the link of any company's careers or job list page. We detect the hiring system behind it automatically.
          </p>
          <div className="grid gap-2 sm:grid-cols-[2fr_1fr_auto]">
            <input
              className="input-field"
              placeholder="https://careers.company.com/jobs"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              required
            />
            <input
              className="input-field"
              placeholder="Company name (optional)"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <button type="submit" className="btn-accent" disabled={adding || !url.trim()}>
              {adding && <Loader2 className="h-4 w-4 animate-spin" />}
              {adding ? 'Checking…' : 'Add'}
            </button>
          </div>
          {message && (
            <p
              className={`mt-2 text-sm ${
                message.kind === 'ok' ? 'text-emerald-700' : message.kind === 'warn' ? 'text-amber-700' : 'text-rose-700'
              }`}
            >
              {message.text}
            </p>
          )}
        </form>
      )}
    </div>
  )
}
