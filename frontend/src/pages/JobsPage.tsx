import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { applyByLabel, JobRow, JobTile, loadView, ViewMenu, viewListClass, type ViewMode } from '../components/jobs/JobViews'
import { tiltProps } from '../components/jobs/tilt'
import { Link } from 'react-router-dom'
import { AlertTriangle, Bell, BellRing, Briefcase, CalendarClock, Clock, ExternalLink, GraduationCap, Globe2, Loader2, MapPin, RefreshCw, Search, Sparkles, X } from 'lucide-react'
import { api, ApiError } from '../api/client'
import type { Company, EligibilityStatus, JobAlert, JobSearchRequest, JobSearchResponse, JobSummary, SortOrder } from '../types/api'
import { ALERTS_CHANGED } from '../components/Layout'
import { JobDetailPanel } from '../components/jobs/JobDetailPanel'
import { postedLabel } from '../components/jobs/format'
import { CompanyLogo } from '../components/jobs/CompanyLogo'
import { MatchRing } from '../components/jobs/Match'
import { activeFilterCount, AppliedFilters, DEFAULT_FILTERS, FilterButton, FilterDialog, type JobFilters } from '../components/jobs/Filters'
import { EligibilityPill, VerifyBadge } from '../components/jobs/Official'
import { setAlertAction } from '../pageActions'
import { SourceChooser, SourceSummary } from '../components/jobs/SourceChooser'
import { loadSearch, saveSearch, searchKey } from '../searchCache'

const POLL_MS = 8000
const READ_POLL_MS = 1500 // while sources are still being read: new jobs join the list this often
const MAX_POLLS = 45 // about six minutes of checking official websites in the background
const MAX_POLL_FAILURES = 8 // then stop until the next search
const PAGE_SIZE = 30
const DEFAULT_DAYS = 30
function savedAgo(t: number): string {
  const min = Math.round((Date.now() - t) / 60000)
  if (min < 1) return 'just now'
  if (min < 60) return `${min} min ago`
  const h = Math.round(min / 60)
  return `${h} ${h === 1 ? 'hour' : 'hours'} ago`
}

type SearchOpts = { refresh?: boolean; offset?: number; keywords?: string; location?: string; alertId?: number | null }

function filtersFrom(search: JobSearchRequest): JobFilters {
  const f = { ...DEFAULT_FILTERS }
  for (const key of Object.keys(DEFAULT_FILTERS) as (keyof JobFilters)[]) {
    const v = search[key as keyof JobSearchRequest]
    if (v !== undefined && v !== null) (f as Record<string, unknown>)[key] = v
  }
  if (f.sort === 'relevance') f.sort = 'match'
  return f
}

const JOB_TYPE_LABELS: Record<string, string> = {
  'full-time': 'Full-time',
  'part-time': 'Part-time',
  internship: 'Internship',
  contract: 'Contract',
}

/** The groups of the "Best for you" order (the server sorts the same way). */
type Tier = 'eligible' | 'check' | 'unknown' | 'not_eligible' | 'closed'
function tierOf(status: EligibilityStatus | undefined): Tier {
  if (status === 'eligible' || status === 'check' || status === 'not_eligible' || status === 'closed') return status
  return 'unknown'
}
const TIERS: Record<Tier, { title: string; hint: string; dot: string }> = {
  eligible: { title: 'Eligible', hint: 'You meet every rule in the official advertisement', dot: 'bg-emerald-500' },
  check: { title: 'Likely eligible', hint: 'Most rules met; a few points to check in the advertisement', dot: 'bg-amber-400' },
  unknown: { title: 'Eligibility not known yet', hint: 'No rules stated, or the advertisement is still being read', dot: 'bg-slate-300' },
  not_eligible: { title: 'Not eligible', hint: 'A rule in the official advertisement is not met', dot: 'bg-rose-400' },
  closed: { title: 'Closed', hint: 'The last date has passed', dot: 'bg-rose-300' },
}

export function JobsPage() {
  const [directory, setDirectory] = useState<Company[] | null>(null)
  const [picked, setPicked] = useState<Set<number>>(new Set())
  const [chooserOpen, setChooserOpen] = useState(true)
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [jobBoards, setJobBoards] = useState(false)
  const [profileReady, setProfileReady] = useState(false)
  const [eligibleOnly, setEligibleOnly] = useState(false)
  const [view, setView] = useState<ViewMode>(loadView)

  const [keywords, setKeywords] = useState('')
  const [location, setLocation] = useState('')
  const [filters, setFilters] = useState<JobFilters>({ ...DEFAULT_FILTERS, postedWithinDays: DEFAULT_DAYS })
  const [result, setResult] = useState<JobSearchResponse | null>(null)
  const [searching, setSearching] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [openJob, setOpenJob] = useState<JobSummary | null>(null)
  const [alerts, setAlerts] = useState<JobAlert[]>([])
  const [activeAlert, setActiveAlert] = useState<JobAlert | null>(null)
  const [alertNote, setAlertNote] = useState<string | null>(null)
  const searchId = useRef(0)
  const polls = useRef(0)
  const pollFailures = useRef(0) // polls in a row that got no answer
  const [pollRetry, setPollRetry] = useState(0) // bumped to try a failed poll again
  // when the list on screen is a saved one from this browser (shown while the server checks for new jobs)
  const [savedAt, setSavedAt] = useState<number | null>(null)
  const sources = useRef<number[]>([]) // the sources the current search reads, for the saved-search key
  const lastKey = useRef<string | null>(null) // the saved-search key of the search on screen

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
      allSites: false, // the sources are the ones ticked in the chooser
      verification: f.verification,
      eligibility: f.eligibility,
      hideNotEligible: f.hideNotEligible,
      locations: f.locations,
      closingWithinDays: f.closingWithinDays,
      postedFrom: f.postedFrom,
      postedTo: f.postedTo,
      limit: PAGE_SIZE,
      offset: extra.offset ?? 0,
      refresh: extra.refresh,
      background: true, // the list shows each source's jobs as soon as that source has answered
    }),
    [keywords, location, activeAlert],
  )

  const runSearch = useCallback(
    async (f: JobFilters = filters, opts: SearchOpts = {}) => {
      const id = ++searchId.current
      polls.current = 0
      pollFailures.current = 0
      setSearching(true)
      setError(null)
      setSavedAt(null)
      const req = request(f, opts)
      const key = await searchKey(req, sources.current).catch(() => null)
      lastKey.current = key
      // a search run before: show the saved list at once (unless the user asked to read the sites again)
      if (key && !opts.refresh) {
        const saved = await loadSearch(key).catch(() => null)
        if (saved && id === searchId.current) {
          setResult(saved.response)
          setSavedAt(saved.savedAt)
        }
      }
      try {
        const res = await api.searchJobs(req)
        if (id !== searchId.current) return // a newer search has started
        setResult(res)
        setSavedAt(null)
        if (key) void saveSearch(key, res)
      } catch (e) {
        if (id === searchId.current) setError(e instanceof ApiError ? e.detail : 'The search failed. Please try again.')
      } finally {
        if (id === searchId.current) setSearching(false)
      }
    },
    [filters, request],
  )

  // nothing is searched on arrival: the user first ticks where to look (nothing is ticked at first)
  useEffect(() => {
    api
      .jobsMeta()
      .then((m) => {
        setJobBoards(m.jobBoards)
        setProfileReady(m.profileReady)
      })
      .catch(() => setJobBoards(false))
    api
      .listCompanies('', 5000)
      .then((all) => {
        setDirectory(all)
        setPicked(new Set()) // nothing is ticked on arrival
      })
      .catch(() => setDirectory([]))
    api.listAlerts().then(setAlerts).catch(() => setAlerts([]))
  }, [])

  // jobs found on third-party sites are checked on the official website in the background: refresh the
  // list quietly while that is going on, so confirmed jobs appear as they are found
  useEffect(() => {
    const reading = !!result?.reading?.active
    if (!result || searching || loadingMore) return
    if (!reading && (result.checking.pending === 0 || polls.current >= MAX_POLLS)) return
    if (pollFailures.current >= MAX_POLL_FAILURES) return
    const id = searchId.current
    const t = window.setTimeout(async () => {
      if (!reading) polls.current += 1
      try {
        const res = await api.searchJobs({
          ...request(filters, { offset: 0 }),
          limit: Math.max(PAGE_SIZE, result.jobs.length),
          refresh: false,
        })
        pollFailures.current = 0
        if (id === searchId.current) {
          setResult(res)
          // the finished list is the one kept in this browser for next time
          if (reading && !res.reading?.active && lastKey.current) void saveSearch(lastKey.current, res)
        }
      } catch {
        // no answer this time (the connection dropped, the server is busy): try again a little later
        pollFailures.current += 1
        if (id === searchId.current) setPollRetry((n) => n + 1)
      }
    }, (reading ? READ_POLL_MS : POLL_MS) * (1 + pollFailures.current))
    return () => window.clearTimeout(t)
  }, [result, searching, loadingMore, filters, request, pollRetry])

  /** Step 2 done: save the ticked sources, then search them over the chosen time range. */
  async function startSearch() {
    setChooserOpen(false)
    setActiveAlert(null)
    // "only jobs I can apply for": checked against the profile, the ones that do not fit are left out
    const next: JobFilters = {
      ...filters,
      eligibility: eligibleOnly ? 'possible' : null,
      hideNotEligible: eligibleOnly,
      sort: eligibleOnly ? 'match' : filters.sort,
    }
    setFilters(next)
    // with nothing ticked, "only jobs I can apply for" looks through every source
    const ids = picked.size === 0 && eligibleOnly ? (directory ?? []).map((c) => c.id) : [...picked]
    if (picked.size === 0 && eligibleOnly) setPicked(new Set(ids))
    sources.current = ids
    try {
      await api.setCompanies(ids)
    } catch {
      setError('Could not save your choice of sources.')
      return
    }
    runSearch(next, { alertId: null })
  }

  function changeFilters(f: JobFilters) {
    setFilters(f)
    runSearch(f)
  }

  /** Before the first search the filters are only remembered; the search itself starts with "Find jobs". */
  function saveFilters(f: JobFilters) {
    if (started) changeFilters(f)
    else setFilters(f)
  }

  /** How many jobs a set of filters would show; the Filters window shows it on its button. */
  const countFor = useCallback(
    async (f: JobFilters) => (await api.searchJobs({ ...request(f, { offset: 0 }), limit: 1, refresh: false })).total,
    [request],
  )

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
    setKeywords(a.search.keywords ?? '')
    setLocation(a.search.location ?? '')
    setFilters(f)
    setActiveAlert(a)
    setAlertNote(null)
    setChooserOpen(false)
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

  // "Get alerts for this search" lives in the sidebar's Settings menu; this page tells it what to save
  const saveAlertRef = useRef(saveAlert)
  saveAlertRef.current = saveAlert
  useEffect(() => {
    setAlertAction({
      unavailable: !result
        ? 'Run a search first, then save it as an alert here.'
        : activeAlert
          ? 'You are looking at an alert already. Choose "Show all jobs" to save a new one.'
          : null,
      run: () => void saveAlertRef.current(),
    })
  }, [result, activeAlert])
  useEffect(() => () => setAlertAction(null), [])

  const started = result !== null || searching
  const failed = result?.sources.filter((s) => !s.ok) ?? []
  const linkOnly = result?.sources.filter((s) => s.linkOnly && s.careersUrl) ?? []
  const pending = result?.checking.pending ?? 0
  const grouped = filters.sort === 'match'

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">Find jobs</h1>
        <p className="mt-1 text-sm text-slate-600">
          Pick where to look, and narrow it with Filters if you like. Every job is checked against its official advertisement and your profile.
        </p>
      </div>

      {chooserOpen || !started ? (
        <SourceChooser
          directory={directory}
          picked={picked}
          onChange={setPicked}
          filterCount={activeFilterCount(filters)}
          onOpenFilters={() => setFiltersOpen(true)}
          profileReady={profileReady}
          eligibleOnly={eligibleOnly}
          onEligibleOnly={setEligibleOnly}
          onFind={startSearch}
          onCustomAdded={(c) => {
            setDirectory((prev) => [...(prev ?? []).filter((x) => x.id !== c.id), c])
            setPicked((prev) => new Set(prev).add(c.id))
          }}
        />
      ) : (
        <div className="card space-y-3 p-4">
          <SourceSummary
            directory={directory}
            picked={picked}
            days={filters.postedWithinDays}
            onChangeSources={() => setChooserOpen(true)}
            onChangeDays={() => setFiltersOpen(true)}
          />
          <form
            onSubmit={(e) => {
              e.preventDefault()
              setActiveAlert(null) // a new search shows all jobs, not just an alert's new ones
              runSearch(filters, { alertId: null })
            }}
          >
            <div className="grid gap-2 sm:grid-cols-[1.3fr_1fr_auto]">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input className="input-field pl-9" placeholder="Job title, skill or keyword" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
              </div>
              <div className="relative">
                <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input className="input-field pl-9" placeholder="City, state or country" value={location} onChange={(e) => setLocation(e.target.value)} />
              </div>
              <button type="submit" className="btn-accent" disabled={searching}>
                {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                Search
              </button>
            </div>
          </form>
        </div>
      )}

      {alerts.length > 0 && (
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
                  <span className="rounded-full bg-rose-500 px-1.5 text-[11px] font-semibold leading-[18px] text-white">{a.newCount} new</span>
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

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800" role="alert">
          {error}
        </div>
      )}

      {result && !result.profileReady && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-sm text-indigo-900">
          <Sparkles className="h-4 w-4 shrink-0 text-indigo-600" />
          <span className="flex-1">Fill in your profile to see which jobs you are eligible for and how well each one matches you.</span>
          <Link to="/profile" className="btn-accent py-1.5">
            Set up my profile
          </Link>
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

      {searching && !result && (
        <div className="card flex items-center justify-center gap-2 p-10 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin" />
          Gathering jobs from {picked.size} {picked.size === 1 ? 'source' : 'sources'}… the first search can take a minute.
        </div>
      )}

      {result && (
        <section className={`space-y-3 ${searching && savedAt === null ? 'opacity-60 transition-opacity' : ''}`}>
          {savedAt !== null && (
            <p className="flex items-center gap-2 rounded-lg border border-indigo-100 bg-indigo-50/60 px-3 py-2 text-xs text-indigo-900">
              {searching && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Showing your saved results from {savedAgo(savedAt)}.{searching ? ' Checking for new jobs…' : ''}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <FilterButton count={activeFilterCount(filters)} onClick={() => setFiltersOpen(true)} />
            <h2 className="text-base font-semibold text-slate-900">
              {result.total} {result.total === 1 ? 'job' : 'jobs'} found
            </h2>
            <div className="ml-auto flex flex-wrap items-center gap-3">
              <button
                type="button"
                className="btn-secondary py-1.5 text-xs"
                onClick={() => runSearch(filters, { refresh: true })}
                disabled={searching}
                title="Fetch the latest jobs from the chosen sources now"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${searching ? 'animate-spin' : ''}`} />
                Check for new jobs
              </button>
              <ViewMenu value={view} onChange={setView} />
              <label className="flex items-center gap-1.5 text-xs text-slate-500">
                Order
                <select
                  className="rounded-lg border border-slate-200 bg-white py-1.5 pl-2.5 pr-7 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
                  value={filters.sort === 'relevance' ? 'match' : filters.sort}
                  onChange={(e) => changeFilters({ ...filters, sort: e.target.value as SortOrder })}
                >
                  <option value="match">Best for you (eligible first)</option>
                  <option value="newest">Newest first</option>
                </select>
              </label>
            </div>
          </div>

          <AppliedFilters filters={filters} facets={result.facets} onChange={changeFilters} />

          {result.reading?.active && (
            <div className="flex items-center gap-3 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-3 text-sm text-slate-700">
              <Loader2 className="h-4 w-4 shrink-0 animate-spin text-indigo-600" />
              <span className="flex-1">
                Reading sources: {result.reading.done} of {result.reading.total} done. New jobs join the list as each one answers
                {result.reading.pending.length > 0 && <span className="text-slate-500"> (now: {result.reading.pending.join(', ')})</span>}.
              </span>
              <span className="h-1.5 w-24 shrink-0 overflow-hidden rounded-full bg-indigo-100">
                <span
                  className="block h-full rounded-full bg-indigo-500 transition-all"
                  style={{ width: `${Math.round((100 * result.reading.done) / Math.max(1, result.reading.total))}%` }}
                />
              </span>
            </div>
          )}

          {pending > 0 && (
            <div className="flex items-center gap-3 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-3 text-sm text-slate-700">
              <Loader2 className="h-4 w-4 shrink-0 animate-spin text-indigo-600" />
              <span className="flex-1">
                Checking {pending} more {pending === 1 ? 'job' : 'jobs'} on the hiring organisations' own websites. Confirmed jobs appear here
                as they are found.
              </span>
            </div>
          )}

          {linkOnly.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <p>
                {linkOnly.length === 1 ? 'This careers site does' : 'These careers sites do'} not let tools read their job lists, so
                {linkOnly.length === 1 ? ' it is' : ' they are'} not searched here. Open {linkOnly.length === 1 ? 'it' : 'them'} directly:
              </p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {linkOnly.map((s) => (
                  <a
                    key={s.name}
                    href={s.careersUrl ?? undefined}
                    target="_blank"
                    rel="noreferrer"
                    title={s.message ?? undefined}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-0.5 font-medium text-indigo-700 hover:border-indigo-300 hover:bg-indigo-50"
                  >
                    {s.name.replace(/\s*\((official)\)\s*$/i, '')} <ExternalLink className="h-3 w-3" />
                  </a>
                ))}
              </div>
            </div>
          )}

          {failed.length > 0 && (
            <details className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
              <summary className="cursor-pointer">
                <AlertTriangle className="mr-1 inline h-3.5 w-3.5" />
                {failed.length} {failed.length === 1 ? 'source' : 'sources'} could not be read right now; showing saved jobs
              </summary>
              <ul className="mt-1 space-y-0.5 text-slate-700">
                {failed.map((s) => {
                  const careers = directory?.find((c) => c.id === s.companyId)?.careersUrl
                  return (
                    <li key={s.name}>
                      <span className="font-medium">{s.name}:</span> {s.message}
                      {careers && (
                        <a href={careers} target="_blank" rel="noreferrer" className="ml-1.5 inline-flex items-center gap-0.5 font-medium text-indigo-600 hover:underline">
                          Open its careers page <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </li>
                  )
                })}
              </ul>
            </details>
          )}

          {result.jobs.length === 0 ? (
            <div className="card p-8 text-center text-sm text-slate-600">
              {result.reading?.active
                ? 'Looking through your sources… jobs appear here as soon as each source answers.'
                : activeAlert
                ? 'No new jobs for this alert yet. We check again every hour while Job Radar is open.'
                : pending > 0 && filters.verification === 'verified'
                  ? 'No confirmed jobs yet. The jobs found are still being checked on the official websites.'
                  : 'No jobs match this search. Try a longer time range, fewer filters, or more sources.'}
            </div>
          ) : (
            <ul className={viewListClass(view)}>
              {result.jobs.map((job, i) => {
                const tier = tierOf(job.eligibility?.status)
                const prev = i > 0 ? tierOf(result.jobs[i - 1].eligibility?.status) : null
                const open = () => setOpenJob(job)
                return (
                  <Fragment key={job.id}>
                    {grouped && result.profileReady && tier !== prev && (
                      <li className={`col-span-full ${view === 'compact' ? 'bg-slate-50 px-4 py-2' : `px-1 pb-0.5 ${i > 0 ? 'pt-4' : ''}`}`}>
                        <div className="flex items-baseline gap-2">
                          <span className={`h-2 w-2 shrink-0 translate-y-[-1px] rounded-full ${TIERS[tier].dot}`} />
                          <h3 className="text-sm font-semibold text-slate-900">{TIERS[tier].title}</h3>
                          <span className="text-xs text-slate-500">{TIERS[tier].hint} · best match first</span>
                        </div>
                      </li>
                    )}
                    <li className="min-w-0">
                      {view === 'compact' ? (
                        <JobRow job={job} onOpen={open} />
                      ) : view === 'grid' || view === 'tiles' ? (
                        <JobTile job={job} tile={view === 'tiles'} onOpen={open} />
                      ) : (
                        <JobCard job={job} onOpen={open} />
                      )}
                    </li>
                  </Fragment>
                )
              })}
            </ul>
          )}

          {result.jobs.length < result.total && (
            <div className="pt-1 text-center">
              <button type="button" className="btn-secondary" onClick={loadMore} disabled={loadingMore}>
                {loadingMore && <Loader2 className="h-4 w-4 animate-spin" />}
                Show more jobs ({result.total - result.jobs.length} more)
              </button>
            </div>
          )}
        </section>
      )}


      <FilterDialog
        open={filtersOpen}
        filters={filters}
        facets={result?.facets ?? null}
        profileReady={result?.profileReady ?? false}
        jobBoards={jobBoards}
        countFor={countFor}
        onSave={saveFilters}
        onClose={() => setFiltersOpen(false)}
      />
      <JobDetailPanel job={openJob} onClose={() => setOpenJob(null)} />
    </div>
  )
}

function JobCard({ job, onOpen }: { job: JobSummary; onOpen: () => void }) {
  const m = job.match
  return (
    <button
      type="button"
      onClick={onOpen}
      {...tiltProps}
      className="card-3d group block w-full rounded-xl p-5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
    >
      <div className="flex items-start gap-3">
        <CompanyLogo name={job.company} logoUrl={job.logoUrl} size="lg" />
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-2">
            <h3 className="min-w-0 flex-1 text-[15px] font-semibold leading-snug text-slate-900 group-hover:text-indigo-700">{job.title}</h3>
            <span className="shrink-0">
              <EligibilityPill result={job.eligibility} />
            </span>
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
              <span className="line-clamp-1 min-w-0 flex-1 text-xs text-slate-500">{job.eligibility.summary}</span>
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

          <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500">
            {job.jobType || job.employmentType ? (
              <span className="inline-flex items-center gap-1">
                <Briefcase className="h-3.5 w-3.5 text-slate-400" />
                {job.jobType ? JOB_TYPE_LABELS[job.jobType] : job.employmentType}
              </span>
            ) : null}
            {postedLabel(job.postedAt) && (
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5 text-slate-400" />
                {postedLabel(job.postedAt)}
              </span>
            )}
            {job.experienceRange && (
              <span className="inline-flex items-center gap-1">
                <GraduationCap className="h-3.5 w-3.5 text-slate-400" />
                {job.experienceRange === '0-1' ? 'Fresher' : `${job.experienceRange} yrs`}
              </span>
            )}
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
