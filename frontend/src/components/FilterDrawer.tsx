import { RotateCcw, SlidersHorizontal, X } from 'lucide-react'
import type { ManualFilterOverrides, SourceItem } from '../types/api'
import { splitCommaList } from '../utils/format'

const EXAM_OPTIONS = ['NET', 'CSIR-NET', 'UGC-NET', 'GATE', 'SET', 'JRF', 'SLET']
const CATEGORY_OPTIONS = ['UR', 'EWS', 'OBC', 'SC', 'ST']

export function FilterDrawer({
  open,
  onClose,
  filters,
  sources,
  onChange,
  onApply,
  onReset,
  applying,
}: {
  open: boolean
  onClose: () => void
  filters: ManualFilterOverrides
  sources: SourceItem[]
  onChange: (next: ManualFilterOverrides) => void
  onApply: () => void
  onReset: () => void
  applying?: boolean
}) {
  if (!open) return null

  const toggleExam = (exam: string) => {
    const exists = filters.exams.includes(exam)
    onChange({
      ...filters,
      exams: exists ? filters.exams.filter((e) => e !== exam) : [...filters.exams, exam],
    })
  }

  return (
    <div className="card p-5 mb-5 border-indigo-200/70 bg-white">
      <div className="flex items-center justify-between pb-4 mb-4 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            Eligibility &amp; Preference Filters
          </h3>
          <span className="text-xs text-slate-500 hidden sm:inline">
            Updates verdicts live via evaluation engine
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          aria-label="Close filters"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div>
          <label className="label-text">Qualifications / Degrees</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. B.Sc., M.Sc."
            value={filters.degrees.join(', ')}
            onChange={(e) => onChange({ ...filters, degrees: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Subjects / Disciplines</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. Mathematics, Statistics"
            value={filters.subjects.join(', ')}
            onChange={(e) => onChange({ ...filters, subjects: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Max Experience (Years)</label>
          <input
            type="number"
            min={0}
            step={0.5}
            className="input-field"
            placeholder="0"
            value={filters.experience_years ?? ''}
            onChange={(e) =>
              onChange({
                ...filters,
                experience_years: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </div>

        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="label-text">Age (Yrs)</label>
            <input
              type="number"
              min={16}
              max={70}
              className="input-field"
              placeholder="25"
              value={filters.age_years ?? ''}
              onChange={(e) =>
                onChange({
                  ...filters,
                  age_years: e.target.value === '' ? null : Number(e.target.value),
                })
              }
            />
          </div>
          <div>
            <label className="label-text">Category</label>
            <select
              className="input-field"
              value={filters.category}
              onChange={(e) => onChange({ ...filters, category: e.target.value })}
            >
              {CATEGORY_OPTIONS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="label-text">Marks %</label>
          <input
            type="number"
            min={0}
            max={100}
            step={0.5}
            className="input-field"
            placeholder="65"
            value={filters.marks_percent ?? ''}
            onChange={(e) =>
              onChange({
                ...filters,
                marks_percent: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </div>

        <div>
          <label className="label-text">Keywords</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. Assistant Professor, JRF"
            value={filters.keywords.join(', ')}
            onChange={(e) => onChange({ ...filters, keywords: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Source Website</label>
          <select
            className="input-field"
            value={filters.source_id ?? ''}
            onChange={(e) =>
              onChange({
                ...filters,
                source_id: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          >
            <option value="">All Websites</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col justify-end gap-2 pb-1">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              checked={filters.has_phd}
              onChange={(e) => onChange({ ...filters, has_phd: e.target.checked })}
            />
            Have Ph.D.
          </label>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              checked={filters.is_pwbd}
              onChange={(e) => onChange({ ...filters, is_pwbd: e.target.checked })}
            />
            PwBD Relaxation
          </label>
        </div>
      </div>

      {/* Exams pills */}
      <div className="mt-4 pt-4 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="label-text mb-2">Qualifying Exams (NET / GATE / SET)</span>
          <div className="flex flex-wrap gap-1.5">
            {EXAM_OPTIONS.map((exam) => {
              const active = filters.exams.includes(exam)
              return (
                <button
                  key={exam}
                  type="button"
                  onClick={() => toggleExam(exam)}
                  className={`rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                    active
                      ? 'border-indigo-600 bg-indigo-50 text-indigo-700'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {exam}
                </button>
              )
            })}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0 self-end">
          <button type="button" onClick={onReset} className="btn-secondary text-xs">
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
          <button
            type="button"
            onClick={onApply}
            disabled={applying}
            className="btn-accent text-xs"
          >
            {applying ? 'Evaluating...' : 'Apply & Re-evaluate'}
          </button>
        </div>
      </div>
    </div>
  )
}
