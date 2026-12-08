import { Link } from 'react-router-dom'
import {
  Bookmark,
  Building2,
  CalendarClock,
  CheckCircle,
  ChevronRight,
  Globe,
  IndianRupee,
} from 'lucide-react'
import type { JobListItem } from '../types/api'
import { VerdictBadge } from './VerdictBadge'
import { formatDate, formatDeadlineMeta } from '../utils/format'

export function JobCard({ job }: { job: JobListItem }) {
  const deadline = formatDeadlineMeta(job.days_left, job.last_date)

  const deadlineClasses =
    deadline.tone === 'urgent'
      ? 'text-rose-700 bg-rose-50 border-rose-200'
      : deadline.tone === 'soon'
      ? 'text-amber-800 bg-amber-50 border-amber-200'
      : deadline.tone === 'closed'
      ? 'text-slate-500 bg-slate-100 border-slate-200 line-through'
      : 'text-slate-700 bg-slate-50 border-slate-200'

  const sourceLabel =
    job.sources_seen.length === 0
      ? 'Official Upload'
      : job.sources_seen.length === 1
      ? job.sources_seen[0]
      : `${job.sources_seen[0]} +${job.sources_seen.length - 1}`

  return (
    <Link
      to={`/jobs/${job.id}`}
      className="group block card p-5 transition-all hover:border-slate-300 hover:shadow-card-hover focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
    >
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[16px] font-semibold text-slate-900 group-hover:text-indigo-700 transition-colors truncate">
              {job.post_title}
            </h3>
            {job.tracker_status === 'saved' && (
              <span className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700">
                <Bookmark className="h-3 w-3" />
                Saved
              </span>
            )}
            {job.tracker_status === 'applied' && (
              <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                <CheckCircle className="h-3 w-3" />
                Applied
              </span>
            )}
          </div>

          <div className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
            <Building2 className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="truncate">{job.organization}</span>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0 self-start">
          <VerdictBadge verdict={job.verdict} />
          <ChevronRight className="h-4 w-4 text-slate-300 group-hover:text-slate-600 group-hover:translate-x-0.5 transition-all hidden sm:block" />
        </div>
      </div>

      {/* Essential uncluttered metadata strip */}
      <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-2 text-xs">
        <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-200/80 bg-slate-50 px-2.5 py-1 font-medium text-slate-700">
          <IndianRupee className="h-3.5 w-3.5 text-slate-400" />
          {job.pay_level || 'Pay level in PDF'}
        </span>

        <span
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-medium ${deadlineClasses}`}
        >
          <CalendarClock className="h-3.5 w-3.5" />
          <span>{deadline.label}</span>
          {job.last_date && job.days_left !== null && (
            <span className="opacity-75 font-normal">({formatDate(job.last_date)})</span>
          )}
        </span>

        {job.start_date && (
          <span className="text-slate-500">
            Opens {formatDate(job.start_date)}
          </span>
        )}

        <span
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-200/70 bg-white px-2.5 py-1 text-slate-600 sm:ml-auto"
          title={job.sources_seen.join(', ')}
        >
          <Globe className="h-3.5 w-3.5 text-slate-400" />
          {sourceLabel}
        </span>
      </div>
    </Link>
  )
}
