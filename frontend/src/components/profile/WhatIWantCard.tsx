import type { Dispatch, SetStateAction } from 'react'
import type { ProfileWhatIWant } from '../../types/api'
import { splitCommaList } from '../../utils/format'

const JOB_TYPE_CHIPS = ['Faculty / Teaching', 'Research / JRF / SRF', 'Non-Teaching / Admin', 'PSU / Scientific']

interface WhatIWantCardProps {
  want: ProfileWhatIWant
  setWant: Dispatch<SetStateAction<ProfileWhatIWant>>
}

/** "What I Want" form: optional preference filters (job type, location, pay level, keywords). */
export function WhatIWantCard({ want, setWant }: WhatIWantCardProps) {
  const toggleJobType = (jt: string) => {
    setWant((prev) => ({
      ...prev,
      job_types: prev.job_types.includes(jt)
        ? prev.job_types.filter((x) => x !== jt)
        : [...prev.job_types, jt],
    }))
  }

  return (
    <div className="card p-6 space-y-5">
      <div>
        <h2 className="text-base font-semibold text-slate-900">What I Want (Preference Filters)</h2>
        <p className="text-xs text-slate-500">
          Optional filters used in Manual and Hybrid modes to focus on roles you care about
        </p>
      </div>

      <div>
        <label className="label-text mb-2">Preferred Job Types</label>
        <div className="flex flex-wrap gap-2">
          {JOB_TYPE_CHIPS.map((jt) => {
            const active = want.job_types.includes(jt)
            return (
              <button
                key={jt}
                type="button"
                onClick={() => toggleJobType(jt)}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {jt}
              </button>
            )
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label className="label-text">Preferred States / Cities</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. Delhi, West Bengal, All India"
            value={want.preferred_states.join(', ')}
            onChange={(e) => setWant({ ...want, preferred_states: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Minimum Pay Level (7th CPC)</label>
          <input
            type="number"
            min={1}
            max={18}
            className="input-field"
            placeholder="e.g. 6 or 10"
            value={want.min_pay_level ?? ''}
            onChange={(e) =>
              setWant({
                ...want,
                min_pay_level: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </div>

        <div>
          <label className="label-text">Focus Keywords (comma-separated)</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. Mathematics, Assistant Professor, Superintendent"
            value={want.keywords.join(', ')}
            onChange={(e) => setWant({ ...want, keywords: splitCommaList(e.target.value) })}
          />
        </div>
      </div>
    </div>
  )
}
