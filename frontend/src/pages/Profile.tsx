import React, { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Plus,
  Save,
  Sliders,
  Sparkles,
  UploadCloud,
  UserCheck,
} from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../context/AppContext'
import type { MatchMode, ProfileWhatIWant, ProfileWhoIAm } from '../types/api'
import { splitCommaList } from '../utils/format'

const DEFAULT_WHO: ProfileWhoIAm = {
  highest_degree: 'M.Sc.',
  degrees: ['B.Sc.', 'M.Sc.'],
  subjects: ['Mathematics'],
  marks_percent: 65,
  exams: ['NET', 'GATE'],
  has_phd: false,
  experience_years: 0,
  dob: null,
  age_years: 25,
  category: 'UR',
  is_pwbd: false,
  skills: [],
}

const DEFAULT_WANT: ProfileWhatIWant = {
  job_types: [],
  preferred_states: [],
  min_pay_level: null,
  keywords: [],
}

const EXAM_CHIPS = ['NET', 'CSIR-NET', 'UGC-NET', 'GATE', 'SET', 'JRF', 'SLET']
const JOB_TYPE_CHIPS = ['Faculty / Teaching', 'Research / JRF / SRF', 'Non-Teaching / Admin', 'PSU / Scientific']

export function Profile() {
  const {
    profiles,
    activeProfile,
    activeProfileId,
    setActiveProfileId,
    setMatchMode,
    refreshProfiles,
  } = useApp()

  const [name, setName] = useState('')
  const [mode, setMode] = useState<MatchMode>('hybrid')
  const [who, setWho] = useState<ProfileWhoIAm>(DEFAULT_WHO)
  const [want, setWant] = useState<ProfileWhatIWant>(DEFAULT_WANT)
  const [cvFilename, setCvFilename] = useState<string | null>(null)
  const [creatingNew, setCreatingNew] = useState(false)

  const [saving, setSaving] = useState(false)
  const [uploadingCv, setUploadingCv] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (activeProfile && !creatingNew) {
      setName(activeProfile.name)
      setMode(activeProfile.mode || 'hybrid')
      setWho({ ...DEFAULT_WHO, ...(activeProfile.who_i_am || {}) })
      setWant({ ...DEFAULT_WANT, ...(activeProfile.what_i_want || {}) })
      setCvFilename(activeProfile.cv_filename ?? null)
    }
  }, [activeProfile, creatingNew])

  const handleStartNewProfile = () => {
    setCreatingNew(true)
    setName('New Eligibility Profile')
    setMode('manual_only')
    setWho(DEFAULT_WHO)
    setWant(DEFAULT_WANT)
    setCvFilename(null)
    setSuccess(null)
    setError(null)
  }

  const handleCvUpload = async (file: File) => {
    setError(null)
    setSuccess(null)
    setUploadingCv(true)
    try {
      const res = await api.uploadCv(file, {
        profile_id: !creatingNew && activeProfileId ? activeProfileId : undefined,
        name: name.trim() || undefined,
      })
      const parsedWho = res.who_i_am ?? res.profile?.who_i_am
      if (parsedWho) {
        setWho((prev) => ({ ...prev, ...parsedWho }))
      }
      setCvFilename(res.filename || res.cv_filename || file.name)
      if (mode === 'manual_only') setMode('hybrid')
      await refreshProfiles()
      setSuccess(`CV "${file.name}" parsed. Review extracted fields below and save when ready.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CV upload failed')
    } finally {
      setUploadingCv(false)
    }
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) {
      setError('Profile name is required.')
      return
    }
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      if (creatingNew || !activeProfileId) {
        const created = await api.createProfile({
          name: name.trim(),
          mode,
          who_i_am: who,
          what_i_want: want,
        })
        await refreshProfiles()
        setActiveProfileId(created.id)
        setCreatingNew(false)
        setSuccess(`Created profile "${created.name}".`)
      } else {
        const updated = await api.updateProfile(activeProfileId, {
          name: name.trim(),
          mode,
          who_i_am: who,
          what_i_want: want,
        })
        await refreshProfiles()
        setSuccess(`Saved changes to "${updated.name}".`)
      }
      setMatchMode(mode)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save profile')
    } finally {
      setSaving(false)
    }
  }

  const toggleExam = (exam: string) => {
    setWho((prev) => ({
      ...prev,
      exams: prev.exams.includes(exam)
        ? prev.exams.filter((e) => e !== exam)
        : [...prev.exams, exam],
    }))
  }

  const toggleJobType = (jt: string) => {
    setWant((prev) => ({
      ...prev,
      job_types: prev.job_types.includes(jt)
        ? prev.job_types.filter((x) => x !== jt)
        : [...prev.job_types, jt],
    }))
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Eligibility Profiles
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Use a CV, pure manual filters (no CV needed), or Hybrid mode. Switch between multiple
            saved profiles anytime.
          </p>
        </div>

        <button type="button" onClick={handleStartNewProfile} className="btn-secondary w-fit">
          <Plus className="h-4 w-4" />
          New Profile
        </button>
      </div>

      {/* Saved Profiles switcher pills */}
      {profiles.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {profiles.map((p) => {
            const active = !creatingNew && p.id === activeProfileId
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setCreatingNew(false)
                  setActiveProfileId(p.id)
                  setSuccess(null)
                  setError(null)
                }}
                className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                <UserCheck className="h-3.5 w-3.5" />
                <span>{p.name}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] uppercase ${
                    active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
                  }`}
                >
                  {p.mode.replace('_', ' ')}
                </span>
              </button>
            )
          })}
          {creatingNew && (
            <span className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-800">
              Creating New Profile...
            </span>
          )}
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
          <span>{success}</span>
        </div>
      )}

      {/* 3-Mode Selector Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
        {(
          [
            {
              value: 'cv_only' as MatchMode,
              title: 'Upload CV (CV Only)',
              desc: 'Drop PDF/DOCX/TXT CV → auto-extract qualifications, exams & experience.',
              icon: FileText,
            },
            {
              value: 'manual_only' as MatchMode,
              title: 'Manual Eligibility Form',
              desc: 'Works completely without a CV — match strictly by fields you fill below.',
              icon: Sliders,
            },
            {
              value: 'hybrid' as MatchMode,
              title: 'Hybrid (CV + Filters)',
              desc: 'Start from your CV, edit any field freely, and layer preference filters.',
              icon: Sparkles,
            },
          ] as const
        ).map((m) => {
          const Icon = m.icon
          const selected = mode === m.value
          return (
            <button
              key={m.value}
              type="button"
              onClick={() => setMode(m.value)}
              className={`text-left rounded-xl border p-4 transition-all ${
                selected
                  ? 'border-indigo-500 bg-indigo-50/50 ring-2 ring-indigo-500/15'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between">
                <div
                  className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                    selected ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </div>
                {selected && (
                  <span className="text-[11px] font-semibold text-indigo-700 bg-indigo-100 rounded-full px-2 py-0.5">
                    Selected
                  </span>
                )}
              </div>
              <div className="mt-3 text-sm font-semibold text-slate-900">{m.title}</div>
              <p className="mt-1 text-xs text-slate-500 leading-relaxed">{m.desc}</p>
            </button>
          )
        })}
      </div>

      {/* CV Upload Dropzone (shown for cv_only and hybrid) */}
      {mode !== 'manual_only' && (
        <div className="card p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Upload Your CV</h2>
              <p className="text-xs text-slate-500">
                Supports PDF, DOCX, or TXT — extracted values populate the form below for your
                confirmation
              </p>
            </div>
            {cvFilename && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
                <FileText className="h-3.5 w-3.5" />
                Loaded: {cvFilename}
              </span>
            )}
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(false)
              const file = e.dataTransfer.files?.[0]
              if (file) handleCvUpload(file)
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
              dragOver
                ? 'border-indigo-500 bg-indigo-50/70'
                : 'border-slate-300 bg-slate-50/70 hover:border-indigo-400'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) handleCvUpload(file)
                e.target.value = ''
              }}
            />
            <UploadCloud className="mx-auto h-7 w-7 text-indigo-500 mb-2" />
            <div className="text-sm font-medium text-slate-900">
              {uploadingCv ? 'Parsing CV...' : 'Drop your CV (PDF / DOCX / TXT) or click to upload'}
            </div>
          </div>
        </div>
      )}

      {/* Structured Profile Form */}
      <form onSubmit={handleSave} className="space-y-6">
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
                onChange={(e) => setName(e.target.value)}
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
                onChange={(e) =>
                  setWho({ ...who, experience_years: Number(e.target.value) || 0 })
                }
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
                {['UR', 'EWS', 'OBC', 'SC', 'ST'].map((cat) => (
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

          {/* Exams */}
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

        {/* What I Want (Preferences) */}
        <div className="card p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              What I Want (Preference Filters)
            </h2>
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
                onChange={(e) =>
                  setWant({ ...want, preferred_states: splitCommaList(e.target.value) })
                }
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

        <div className="flex items-center justify-end gap-3">
          {creatingNew && (
            <button
              type="button"
              onClick={() => setCreatingNew(false)}
              className="btn-ghost"
            >
              Cancel
            </button>
          )}
          <button type="submit" disabled={saving} className="btn-accent px-6 py-2.5">
            <Save className="h-4 w-4" />
            {saving ? 'Saving Profile...' : creatingNew ? 'Create Profile' : 'Save Profile'}
          </button>
        </div>
      </form>
    </div>
  )
}
