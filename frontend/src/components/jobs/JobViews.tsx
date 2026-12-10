import { useEffect, useRef, useState } from 'react'
import { AlignJustify, CalendarClock, Check, ChevronDown, Clock, GraduationCap, Globe2, LayoutDashboard, LayoutGrid, LayoutList, MapPin } from 'lucide-react'
import type { JobSummary } from '../../types/api'
import { CompanyLogo } from './CompanyLogo'
import { matchTone, MatchRing } from './Match'
import { EligibilityPill, VerifyBadge } from './Official'
import { postedLabel } from './format'
import { tiltProps } from './tilt'

export type ViewMode = 'list' | 'grid' | 'tiles' | 'compact'

const STORAGE_KEY = 'jobradar.jobView'
const VIEWS: { id: ViewMode; label: string; icon: typeof LayoutList }[] = [
  { id: 'list', label: 'List', icon: LayoutList },
  { id: 'grid', label: 'Grid', icon: LayoutGrid },
  { id: 'tiles', label: 'Tiles', icon: LayoutDashboard },
  { id: 'compact', label: 'Compact', icon: AlignJustify },
]

export function loadView(): ViewMode {
  try {
    const v = localStorage.getItem(STORAGE_KEY)
    if (v === 'list' || v === 'grid' || v === 'tiles' || v === 'compact') return v
  } catch {
    /* storage can be blocked */
  }
  return 'list'
}

/** The class of the <ul> that holds the jobs, per view. */
export function viewListClass(v: ViewMode): string {
  switch (v) {
    case 'grid':
      return 'grid gap-3 sm:grid-cols-2 xl:grid-cols-3'
    case 'tiles':
      return 'grid gap-3 grid-cols-2 md:grid-cols-3 xl:grid-cols-4'
    case 'compact':
      return 'card divide-y divide-slate-100 overflow-hidden'
    default:
      return 'space-y-2.5'
  }
}

/** One "View" button that opens the choice of List, Grid, Tiles and Compact. */
export function ViewMenu({ value, onChange }: { value: ViewMode; onChange: (v: ViewMode) => void }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const current = VIEWS.find((v) => v.id === value) ?? VIEWS[0]

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false)
    const key = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    window.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('mousedown', close)
      window.removeEventListener('keydown', key)
    }
  }, [open])

  function pick(v: ViewMode) {
    onChange(v)
    setOpen(false)
    try {
      localStorage.setItem(STORAGE_KEY, v)
    } catch {
      /* ignore */
    }
  }

  return (
    <div className="relative" ref={box}>
      <button
        type="button"
        className="btn-secondary py-1.5 text-xs"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        title="How to show the jobs"
      >
        <current.icon className="h-3.5 w-3.5" />
        View: {current.label}
        <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div role="menu" aria-label="How to show the jobs" className="card absolute right-0 z-30 mt-1 w-40 p-1">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              type="button"
              role="menuitemradio"
              aria-checked={v.id === value}
              onClick={() => pick(v.id)}
              className={`flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm ${
                v.id === value ? 'bg-indigo-50 font-medium text-indigo-700' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              <v.icon className="h-4 w-4" />
              <span className="flex-1">{v.label}</span>
              {v.id === value && <Check className="h-4 w-4" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export function applyByLabel(applyBy: string): { text: string; urgent: boolean } {
  const days = Math.round((new Date(applyBy + 'T23:59:59').getTime() - Date.now()) / 86400000)
  const date = new Date(applyBy + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  if (days <= 0) return { text: 'Last day to apply', urgent: true }
  if (days <= 3) return { text: `Apply by ${date} (${days} ${days === 1 ? 'day' : 'days'} left)`, urgent: true }
  return { text: `Apply by ${date}`, urgent: false }
}

function ApplyBy({ job }: { job: JobSummary }) {
  if (!job.applyBy) return null
  const a = applyByLabel(job.applyBy)
  return (
    <span className={`inline-flex items-center gap-1 ${a.urgent ? 'font-medium text-rose-700' : 'text-slate-600'}`}>
      <CalendarClock className="h-3.5 w-3.5" />
      {a.text}
    </span>
  )
}

/** A card for the Grid view (left aligned) and the Tiles view (centred, smaller). */
export function JobTile({ job, tile, onOpen }: { job: JobSummary; tile: boolean; onOpen: () => void }) {
  const m = job.match
  const posted = postedLabel(job.postedAt)
  return (
    <button
      type="button"
      onClick={onOpen}
      {...tiltProps}
      className={`card-3d group relative flex h-full w-full flex-col rounded-xl p-4 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 ${
        tile ? 'items-center text-center' : 'text-left'
      }`}
    >
      {tile ? (
        <>
          {m && (
            <span
              title="How well this job matches your profile"
              className={`absolute right-3 top-3 rounded-full px-2 py-0.5 text-[11px] font-semibold ${matchTone(m.score).bg} ${matchTone(m.score).text}`}
            >
              {m.score}% match
            </span>
          )}
          <div className="card-3d-pop">
            <CompanyLogo name={job.company} logoUrl={job.logoUrl} size="lg" />
          </div>
          <h3 className="mt-3 line-clamp-2 text-sm font-semibold leading-snug text-slate-900 group-hover:text-indigo-700">{job.title}</h3>
          <p className="mt-0.5 line-clamp-1 text-xs font-medium text-slate-600">{job.company}</p>
        </>
      ) : (
        <>
          <div className="flex w-full items-start gap-3">
            <span className="card-3d-pop">
              <CompanyLogo name={job.company} logoUrl={job.logoUrl} size="md" />
            </span>
            <div className="min-w-0 flex-1">
              <h3 className="line-clamp-2 text-[15px] font-semibold leading-snug text-slate-900 group-hover:text-indigo-700">{job.title}</h3>
              <p className="mt-0.5 line-clamp-1 text-sm font-medium text-slate-600">{job.company}</p>
            </div>
            {m && (
              <span className="card-3d-pop">
                <MatchRing match={m} size={44} />
              </span>
            )}
          </div>
        </>
      )}

      {job.location && (
        <p className="mt-2 flex max-w-full items-center gap-1 text-xs text-slate-500">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          <span className="truncate">{job.location}</span>
        </p>
      )}

      <div className={`mt-2 flex flex-wrap items-center gap-1.5 ${tile ? 'justify-center' : ''}`}>
        <EligibilityPill result={job.eligibility} />
        {!tile && <VerifyBadge job={job} />}
        {job.isRemote && (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
            <Globe2 className="h-3 w-3" /> Remote
          </span>
        )}
      </div>

      {!tile && m && m.matchedSkills.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {m.matchedSkills.slice(0, 3).map((s) => (
            <span key={s} className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
              ✓ {s}
            </span>
          ))}
        </div>
      )}

      <div className="flex-1" />
      <p className={`mt-3 flex w-full flex-wrap items-center gap-x-3 gap-y-1 border-t border-slate-100 pt-2.5 text-xs text-slate-500 ${tile ? 'justify-center' : ''}`}>
        {posted && (
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-slate-400" />
            {posted}
          </span>
        )}
        {!tile && job.experienceRange && (
          <span className="inline-flex items-center gap-1">
            <GraduationCap className="h-3.5 w-3.5 text-slate-400" />
            {job.experienceRange === '0-1' ? 'Fresher' : `${job.experienceRange} yrs`}
          </span>
        )}
        <ApplyBy job={job} />
      </p>
    </button>
  )
}

/** One dense row for the Compact view: many jobs on one screen, like a table. */
export function JobRow({ job, onOpen }: { job: JobSummary; onOpen: () => void }) {
  const m = job.match
  const posted = postedLabel(job.postedAt)
  return (
    <button type="button" onClick={onOpen} className="group flex w-full items-center gap-3 px-4 py-2.5 text-left transition-all duration-150 hover:translate-x-1 hover:bg-indigo-50/50 hover:shadow-[inset_3px_0_0_0_theme(colors.indigo.500)] focus:bg-slate-50 focus:outline-none">
      <CompanyLogo name={job.company} logoUrl={job.logoUrl} size="sm" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold text-slate-900 group-hover:text-indigo-700">{job.title}</span>
        <span className="block truncate text-xs text-slate-500">
          {job.company}
          {job.location ? ` · ${job.location}` : ''}
        </span>
      </span>
      <span className="hidden w-28 shrink-0 text-xs text-slate-500 md:block">{posted}</span>
      <span className="hidden w-44 shrink-0 text-xs lg:block">
        <ApplyBy job={job} />
      </span>
      <span className="hidden shrink-0 sm:block">
        <EligibilityPill result={job.eligibility} />
      </span>
      <span className={`w-12 shrink-0 text-right text-sm font-semibold tabular-nums ${m ? matchTone(m.score).text : 'text-slate-300'}`}>
        {m ? `${m.score}%` : '–'}
      </span>
    </button>
  )
}
