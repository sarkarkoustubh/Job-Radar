import {
  Award,
  Calendar,
  CalendarCheck,
  CreditCard,
  IndianRupee,
  MapPin,
  Users,
  UserSquare2,
} from 'lucide-react'
import type { JobDetail } from '../types/api'
import { formatDate } from '../utils/format'

export function KeyFactsGrid({ job }: { job: JobDetail }) {
  const breakdownEntries = Object.entries(job.vacancies_breakdown || {}).filter(
    ([, val]) => val !== null && val !== undefined && val !== ''
  )

  const facts = [
    {
      label: 'Pay Scale / Pay Level',
      value: job.pay_level || 'Refer official PDF',
      icon: IndianRupee,
    },
    {
      label: 'Application Starting Date',
      value: formatDate(job.start_date),
      icon: Calendar,
      highlight: true,
    },
    {
      label: 'Application Last Date',
      value: formatDate(job.last_date),
      icon: CalendarCheck,
      highlight: true,
    },
    {
      label: 'Total Vacancies',
      value:
        job.vacancies_total !== null && job.vacancies_total !== undefined
          ? `${job.vacancies_total} Post${job.vacancies_total === 1 ? '' : 's'}`
          : 'Refer official PDF',
      icon: Users,
      extra:
        breakdownEntries.length > 0 ? (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {breakdownEntries.map(([cat, count]) => (
              <span
                key={cat}
                className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700"
              >
                {cat}: {count}
              </span>
            ))}
          </div>
        ) : null,
    },
    {
      label: 'Age Limit',
      value: job.age_limit || 'Refer official PDF',
      icon: UserSquare2,
    },
    {
      label: 'Application Fee',
      value: job.fee || 'Refer official PDF',
      icon: CreditCard,
    },
    {
      label: 'Selection Process',
      value: job.selection_process || 'Refer official PDF',
      icon: Award,
    },
    {
      label: 'Job Location',
      value: job.location || 'Refer official PDF',
      icon: MapPin,
    },
  ]

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
      {facts.map((fact) => {
        const Icon = fact.icon
        return (
          <div
            key={fact.label}
            className={`rounded-xl border p-4 ${
              fact.highlight
                ? 'border-indigo-200/80 bg-indigo-50/30'
                : 'border-slate-200/90 bg-white'
            }`}
          >
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Icon className="h-3.5 w-3.5 text-slate-400" />
              <span>{fact.label}</span>
            </div>
            <div className="mt-1.5 text-sm font-semibold text-slate-900 leading-snug">
              {fact.value}
            </div>
            {fact.extra}
          </div>
        )
      })}
    </div>
  )
}
