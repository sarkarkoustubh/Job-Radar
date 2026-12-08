import type { Dispatch, SetStateAction } from 'react'
import type { ProfileWhoIAm } from '../../types/api'
import { splitCommaList } from '../../utils/format'

const EXAM_CHIPS = ['NET', 'CSIR-NET', 'UGC-NET', 'GATE', 'SET', 'JRF', 'SLET']
const CATEGORIES = ['UR', 'EWS', 'OBC', 'SC', 'ST']

interface WhoIAmCardProps {
  name: string
  onNameChange: (name: string) => void
  who: ProfileWhoIAm
  setWho: Dispatch<SetStateAction<ProfileWhoIAm>>
}

/** "Who I Am" form: the facts that decide eligibility, plus the profile name. */
export function WhoIAmCard({ name, onNameChange, who, setWho }: WhoIAmCardProps) {
  const toggleExam = (exam: string) => {
    setWho((prev) => ({
      ...prev,
      exams: prev.exams.includes(exam)
        ? prev.exams.filter((e) => e !== exam)
        : [...prev.exams, exam],
    }))
  }

  return (
    <div className="card p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Who I Am (Decides Eligibility)
          </h2>
          <p className="text-xs text-slate-500">
            Checked strictly against official PDF eligibility rules with verbatim evidence
          </p>
        </div>
        <div className="sm:w-72">
          <label className="label-text">Profile Name</label>
          <input
            type="text"
            className="input-field"
            value={name}
            onChange={(e) => onNameChange(e.target.value)}
            required
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div>
          <label className="label-text">Highest Degree</label>
          <input
            type="text"
            className="input-field"
            placeholder="e.g. M.Sc."
            value={who.highest_degree}
            onChange={(e) => setWho({ ...who, highest_degree: e.target.value })}
          />
        </div>

        <div>
          <label className="label-text">All Degrees (comma-separated)</label>
          <input
            type="text"
            className="input-field"
            placeholder="B.Sc., M.Sc."
            value={who.degrees.join(', ')}
            onChange={(e) => setWho({ ...who, degrees: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Subjects / Disciplines</label>
          <input
            type="text"
            className="input-field"
            placeholder="Mathematics, Applied Mathematics"
            value={who.subjects.join(', ')}
            onChange={(e) => setWho({ ...who, subjects: splitCommaList(e.target.value) })}
          />
        </div>

        <div>
          <label className="label-text">Marks / Percentage (%)</label>
          <input
            type="number"
            step={0.1}
            min={0}
            max={100}
            className="input-field"
            value={who.marks_percent ?? ''}
            onChange={(e) =>
              setWho({
                ...who,
                marks_percent: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </div>

        <div>
          <label className="label-text">Relevant Experience (Years)</label>
          <input
            type="number"
            step={0.5}
            min={0}
            className="input-field"
            value={who.experience_years}
            onChange={(e) => setWho({ ...who, experience_years: Number(e.target.value) || 0 })}
          />
        </div>

        <div>
          <label className="label-text">Date of Birth (optional)</label>
          <input
            type="date"
            className="input-field"
            value={who.dob ?? ''}
            onChange={(e) => setWho({ ...who, dob: e.target.value || null })}
          />
        </div>

        <div>
          <label className="label-text">Current Age (Years)</label>
          <input
            type="number"
            min={16}
            max={70}
            className="input-field"
            value={who.age_years ?? ''}
            onChange={(e) =>
              setWho({
                ...who,
                age_years: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </div>

        <div>
          <label className="label-text">Category (Govt. Relaxation)</label>
          <select
            className="input-field"
            value={who.category}
            onChange={(e) => setWho({ ...who, category: e.target.value })}
          >
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col justify-end gap-2 pb-1">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              checked={who.has_phd}
              onChange={(e) => setWho({ ...who, has_phd: e.target.checked })}
            />
            I hold a Ph.D. degree
          </label>
          <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              checked={who.is_pwbd}
              onChange={(e) => setWho({ ...who, is_pwbd: e.target.checked })}
            />
            PwBD (Benchmark Disability)
          </label>
        </div>
      </div>

      <div className="pt-2">
        <label className="label-text mb-2">Qualifying Exams Cleared</label>
        <div className="flex flex-wrap gap-2">
          {EXAM_CHIPS.map((exam) => {
            const active = who.exams.includes(exam)
            return (
              <button
                key={exam}
                type="button"
                onClick={() => toggleExam(exam)}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors ${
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

      <div>
        <label className="label-text">Skills / Tools (comma-separated)</label>
        <input
          type="text"
          className="input-field"
          placeholder="Python, MATLAB, LaTeX, Data Analysis"
          value={who.skills.join(', ')}
          onChange={(e) => setWho({ ...who, skills: splitCommaList(e.target.value) })}
        />
      </div>
    </div>
  )
}
