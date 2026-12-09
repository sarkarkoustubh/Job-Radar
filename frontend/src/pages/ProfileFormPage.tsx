import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, FileText, Lightbulb, Loader2, Save, Sparkles } from 'lucide-react'
import { api, ApiError } from '../api/client'
import {
  AddButton,
  Field,
  LinesInput,
  RemoveButton,
  Section,
  Select,
  TextInput,
  YesNo,
  toFloat,
  toInt,
} from '../components/form/fields'
import { emptyForm } from '../types/api'
import type { Education, Experience, FormFill, FormOptions, ProfileForm } from '../types/api'

interface LocationState {
  fill?: FormFill
  fileName?: string
  manual?: boolean
}

const FALLBACK_OPTIONS: FormOptions = {
  degrees: ['10th', '12th', 'Diploma', 'B.A', 'B.Sc', 'B.Tech', 'B.Com', 'B.Ed', 'BCA', 'B.Pharm', 'M.A', 'M.Sc', 'M.Tech',
    'M.Com', 'M.Ed', 'MBA', 'MCA', 'M.Pharm', 'PhD', 'Post Doc', 'Other'],
  streams: ['Other'],
  instituteCategories: ['Other'],
  sectors: ['Other'],
  employmentTypes: ['Full-time', 'Other'],
  proficiency: ['Native', 'Fluent', 'Proficient', 'Intermediate', 'Basic'],
  categories: ['UR', 'EWS', 'OBC', 'SC', 'ST'],
  acceptedFileTypes: [],
}
const GENDERS: [string, string][] = [
  ['Male', 'Male'],
  ['Female', 'Female'],
  ['Other', 'Other'],
  ['PreferNotToSay', 'Prefer not to say'],
]
const DEGREE_RANK: Record<string, number> = {
  '10th': 1, '12th': 2, Diploma: 3, 'B.A': 4, 'B.Sc': 4, 'B.Tech': 4, 'B.Com': 4, 'B.Ed': 4, BCA: 4, 'B.Pharm': 4,
  'M.A': 5, 'M.Sc': 5, 'M.Tech': 5, 'M.Com': 5, 'M.Ed': 5, MBA: 5, MCA: 5, 'M.Pharm': 5, PhD: 6, 'Post Doc': 7,
}
const SCHOOL = new Set(['10th', '12th'])

let idCounter = 0
const newId = (prefix: string) => `${prefix}-new-${Date.now()}-${idCounter++}`

function newEducation(): Education {
  return {
    id: newId('edu'), level: 'Other', degree: '', degreeText: null, stream: null, streamOther: null, university: null,
    affiliatedTo: null, universityCategory: null, startYear: null, graduationYear: null, currentlyPursuing: false,
    marksOrCgpa: null, specialization: null,
  }
}

function newExperience(): Experience {
  return {
    id: newId('exp'), jobTitle: null, organization: null, sector: null, employmentType: null, startDate: null,
    endDate: null, isCurrentJob: false, durationInYears: null, responsibilities: null,
  }
}

/** Map the parser's index-based paths ("education.0.degree") to entry ids, so markers survive add/remove. */
function verificationKeys(fill: FormFill): Set<string> {
  const keys = new Set<string>()
  for (const path of fill.needsVerification) {
    const m = path.match(/^(education|experience)\.(\d+)\.(\w+)$/)
    if (m) {
      const list = m[1] === 'education' ? fill.form.education : fill.form.experience
      const entry = list[Number(m[2])]
      if (entry) keys.add(`${entry.id}.${m[3]}`)
    } else {
      keys.add(path.replace(/\.\d+$/, ''))
    }
  }
  return keys
}

function monthIndex(v: string | null, end: boolean): number | null {
  if (!v) return null
  const m = v.match(/^(\d{4})(?:-(\d{2}))?/)
  if (!m) return null
  return Number(m[1]) * 12 + (m[2] ? Number(m[2]) - 1 : end ? 11 : 0)
}

function durationYears(x: Experience): number | null {
  const now = new Date()
  const s = monthIndex(x.startDate, false)
  const e = x.isCurrentJob || !x.endDate ? now.getFullYear() * 12 + now.getMonth() : monthIndex(x.endDate, true)
  if (s == null || e == null || e < s) return null
  return Math.round(((e - s + 1) / 12) * 10) / 10
}

function totalExperience(list: Experience[]): number | null {
  const now = new Date()
  const spans = list
    .filter((x) => x.employmentType !== 'Internship')
    .map((x) => [monthIndex(x.startDate, false), x.isCurrentJob || !x.endDate ? now.getFullYear() * 12 + now.getMonth() : monthIndex(x.endDate, true)])
    .filter((s): s is [number, number] => s[0] != null && s[1] != null && s[1] >= s[0])
    .sort((a, b) => a[0] - b[0])
  if (!spans.length) return null
  let months = 0
  let [cs, ce] = spans[0]
  for (const [s, e] of spans.slice(1)) {
    if (s <= ce + 1) ce = Math.max(ce, e)
    else {
      months += ce - cs + 1
      ;[cs, ce] = [s, e]
    }
  }
  months += ce - cs + 1
  return Math.round((months / 12) * 10) / 10
}

function ageFrom(dob: string | null): number | null {
  if (!dob) return null
  const d = new Date(dob)
  if (Number.isNaN(d.getTime())) return null
  const now = new Date()
  let age = now.getFullYear() - d.getFullYear()
  if (now.getMonth() < d.getMonth() || (now.getMonth() === d.getMonth() && now.getDate() < d.getDate())) age -= 1
  return age
}

function validate(form: ProfileForm): string[] {
  const errors: string[] = []
  const p = form.personalInfo
  if (!p.fullName || p.fullName.trim().length < 3) errors.push('Full name (at least 3 letters)')
  else if (!/^[A-Za-z][A-Za-z .'-]{2,99}$/.test(p.fullName.trim())) errors.push('Full name can contain only letters, spaces, . \' and -')
  if (!p.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(p.email)) errors.push('A valid email address')
  if (!p.phoneNumber || !/^[0-9]{10}$/.test(p.phoneNumber)) errors.push('Phone number (10 digits)')
  const age = ageFrom(p.dateOfBirth)
  if (age == null) errors.push('Date of birth')
  else if (age < 18 || age > 70) errors.push('Date of birth (age must be 18 to 70)')
  if (!p.gender) errors.push('Gender')
  if (!form.education.length) errors.push('At least one education entry')
  form.education.forEach((e, i) => {
    const label = e.degree || `Education ${i + 1}`
    if (!e.degree) errors.push(`${label}: degree`)
    if (e.degree === 'Other' && !e.degreeText) errors.push(`${label}: degree name`)
    if (!SCHOOL.has(e.degree) && !e.stream) errors.push(`${label}: stream / subject`)
    if (e.stream === 'Other' && !e.streamOther) errors.push(`${label}: stream name`)
    if (!e.university) errors.push(`${label}: institute / board`)
    if (!e.graduationYear) errors.push(`${label}: year`)
  })
  form.experience.forEach((x, i) => {
    const s = monthIndex(x.startDate, false)
    const e = monthIndex(x.endDate, true)
    if (s != null && e != null && !x.isCurrentJob && e < s) errors.push(`${x.jobTitle || `Job ${i + 1}`}: end date is before start date`)
  })
  if (!form.eligibility.category) errors.push('Category')
  return errors
}

export function ProfileFormPage() {
  const location = useLocation()
  const state = (location.state ?? {}) as LocationState
  const [form, setForm] = useState<ProfileForm | null>(null)
  const [verify, setVerify] = useState<Set<string>>(new Set())
  const [fill, setFill] = useState<FormFill | null>(null)
  const [options, setOptions] = useState<FormOptions>(FALLBACK_OPTIONS)
  const [profileId, setProfileId] = useState<number | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [errors, setErrors] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [savedAt, setSavedAt] = useState<Date | null>(null)
  const [skillDraft, setSkillDraft] = useState('')

  useEffect(() => {
    api.formOptions().then(setOptions).catch(() => undefined)
    api
      .listProfiles()
      .then(async (profiles) => {
        const id = profiles[0]?.id ?? null
        setProfileId(id)
        if (state.fill) {
          setForm(state.fill.form)
          setFill(state.fill)
          setVerify(verificationKeys(state.fill))
          return
        }
        const saved = id != null ? await api.getProfileForm(id) : null
        if (saved) return setForm(saved)
        // a new profile starts with what the user gave when creating their account
        const acc = await api.getAccount().catch(() => null)
        const base = emptyForm()
        if (acc?.account) {
          const a = acc.account
          base.personalInfo = {
            ...base.personalInfo,
            fullName: a.fullName,
            email: acc.email || null,
            phoneNumber: a.phoneNumber,
            dateOfBirth: a.dateOfBirth,
            gender: a.gender || null,
            state: a.state === 'Outside India' ? null : a.state,
            currentCity: a.city,
          }
        }
        setForm(base)
      })
      .catch((e) => setLoadError(e instanceof ApiError ? e.detail : 'Could not reach the server.'))
    // Only on first load: a new upload navigates here with new state.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.key])

  const computed = useMemo(() => {
    if (!form) return null
    const done = form.education.filter((e) => !e.currentlyPursuing && e.degree)
    const top = done.sort((a, b) => (DEGREE_RANK[b.degree] ?? 0) - (DEGREE_RANK[a.degree] ?? 0))[0]
    return {
      age: ageFrom(form.personalInfo.dateOfBirth),
      totalExperience: totalExperience(form.experience),
      highestQualification: top ? (top.degree === 'Other' ? top.degreeText : top.degree) : null,
    }
  }, [form])

  if (loadError) {
    return <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{loadError}</div>
  }
  if (!form) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading your profile…
      </div>
    )
  }

  // --- updates (any edit clears that field's "check" marker) ---
  const touch = (key: string) =>
    setVerify((prev) => {
      if (!prev.has(key)) return prev
      const next = new Set(prev)
      next.delete(key)
      return next
    })
  const setPersonal = (key: keyof ProfileForm['personalInfo'], value: unknown) => {
    touch(`personalInfo.${key}`)
    setForm({ ...form, personalInfo: { ...form.personalInfo, [key]: value } })
    setSavedAt(null)
  }
  const setEdu = (id: string, patch: Partial<Education>) => {
    Object.keys(patch).forEach((k) => touch(`${id}.${k}`))
    setForm({ ...form, education: form.education.map((e) => (e.id === id ? { ...e, ...patch } : e)) })
    setSavedAt(null)
  }
  const setExp = (id: string, patch: Partial<Experience>) => {
    Object.keys(patch).forEach((k) => touch(`${id}.${k}`))
    setForm({ ...form, experience: form.experience.map((x) => (x.id === id ? { ...x, ...patch } : x)) })
    setSavedAt(null)
  }
  const setElig = (patch: Partial<ProfileForm['eligibility']>) => {
    setForm({ ...form, eligibility: { ...form.eligibility, ...patch } })
    setSavedAt(null)
  }
  const setLS = (patch: Partial<ProfileForm['languagesAndSkills']>) => {
    Object.keys(patch).forEach((k) => touch(`languagesAndSkills.${k}`))
    setForm({ ...form, languagesAndSkills: { ...form.languagesAndSkills, ...patch } })
    setSavedAt(null)
  }
  const setAQ = (patch: Partial<ProfileForm['additionalQualifications']>) => {
    Object.keys(patch).forEach((k) => touch(`additionalQualifications.${k}`))
    setForm({ ...form, additionalQualifications: { ...form.additionalQualifications, ...patch } })
    setSavedAt(null)
  }
  const v = (key: string) => verify.has(key)

  async function save() {
    if (!form || profileId == null) return
    const problems = validate(form)
    setErrors(problems)
    if (problems.length) {
      window.scrollTo({ top: 0, behavior: 'smooth' })
      return
    }
    setSaving(true)
    try {
      const payload: ProfileForm = {
        ...form,
        experience: form.experience.map((x) => ({ ...x, durationInYears: durationYears(x), endDate: x.isCurrentJob ? null : x.endDate })),
        additionalQualifications: {
          ...form.additionalQualifications,
          publications: form.additionalQualifications.publications.filter(Boolean),
          awards: form.additionalQualifications.awards.filter(Boolean),
          affiliations: form.additionalQualifications.affiliations.filter(Boolean),
          patents: form.additionalQualifications.patents.filter(Boolean),
        },
        computed: computed ?? form.computed,
      }
      await api.saveProfileForm(profileId, payload)
      setForm(payload)
      setSavedAt(new Date())
      setVerify(new Set())
    } catch (e) {
      setErrors([e instanceof ApiError ? `Could not save: ${e.detail}` : 'Could not save. Please try again.'])
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } finally {
      setSaving(false)
    }
  }

  const fromResume = Boolean(fill)
  const filledCount = fill ? Object.keys(fill.confidence).length : 0
  const suggestedCategory = fill?.suggestions['eligibility.category']
  const ls = form.languagesAndSkills
  const aq = form.additionalQualifications

  return (
    <div className="space-y-5 pb-24">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Your profile</h1>
        <p className="mt-1 text-sm text-slate-600">
          Fields marked <span className="text-rose-500">*</span> are required. Everything else is optional.
        </p>
      </div>

      {fromResume && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-sm text-indigo-900">
          <div className="flex items-start gap-2.5">
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
            <div>
              <p className="font-medium">
                We filled {filledCount} fields from {state.fileName ?? 'your resume'}.
              </p>
              <p className="mt-0.5 text-indigo-800">
                Please review everything. Fields marked <span className="font-medium text-amber-700">Check</span> were
                harder to read. Category and the other eligibility details are always for you to choose.
              </p>
            </div>
          </div>
        </div>
      )}

      {fill && fill.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <ul className="list-disc space-y-0.5 pl-4">
              {fill.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {errors.length > 0 && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900" role="alert">
          <p className="font-medium">Please complete these before saving:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      {!fromResume && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
          <span className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-slate-400" />
            Have a resume? Let us fill the form for you.
          </span>
          <Link to="/" className="font-medium text-indigo-700 hover:underline">
            Upload resume
          </Link>
        </div>
      )}

      {/* 1. Personal */}
      <Section step={1} title="Personal information">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name" required verify={v('personalInfo.fullName')}>
            <TextInput value={form.personalInfo.fullName} onChange={(x) => setPersonal('fullName', x)} maxLength={100} />
          </Field>
          <Field label="Email" required verify={v('personalInfo.email')}>
            <TextInput type="email" value={form.personalInfo.email} onChange={(x) => setPersonal('email', x)} />
          </Field>
          <Field label="Phone number" required verify={v('personalInfo.phoneNumber')} hint="10 digits">
            <div className="flex">
              <span className="inline-flex items-center rounded-l-lg border border-r-0 border-slate-200 bg-slate-50 px-3 text-sm text-slate-500">
                +91
              </span>
              <input
                className="input-field rounded-l-none"
                inputMode="numeric"
                maxLength={10}
                value={form.personalInfo.phoneNumber ?? ''}
                onChange={(e) => setPersonal('phoneNumber', e.target.value.replace(/\D/g, '').slice(0, 10))}
              />
            </div>
          </Field>
          <Field
            label="Date of birth"
            required
            verify={v('personalInfo.dateOfBirth')}
            hint={computed?.age != null ? `Age: ${computed.age} years` : undefined}
          >
            <TextInput type="date" value={form.personalInfo.dateOfBirth} onChange={(x) => setPersonal('dateOfBirth', x || null)} />
          </Field>
          <Field label="Gender" required verify={v('personalInfo.gender')} className="sm:col-span-2">
            <div className="flex flex-wrap items-center gap-4 pt-1.5">
              {GENDERS.map(([value, label]) => (
                <label key={value} className="inline-flex items-center gap-1.5 text-sm text-slate-700">
                  <input
                    type="radio"
                    name="gender"
                    checked={form.personalInfo.gender === value}
                    onChange={() => setPersonal('gender', value)}
                    className="h-4 w-4 accent-indigo-600"
                  />
                  {label}
                </label>
              ))}
            </div>
          </Field>
          <Field label="Current city" verify={v('personalInfo.currentCity')}>
            <TextInput value={form.personalInfo.currentCity} onChange={(x) => setPersonal('currentCity', x || null)} />
          </Field>
          <Field label="State" verify={v('personalInfo.state')}>
            <TextInput value={form.personalInfo.state} onChange={(x) => setPersonal('state', x || null)} />
          </Field>
          {form.personalInfo.currentCity && (
            <Field label="Willing to relocate?">
              <YesNo name="relocate" value={form.personalInfo.willingToRelocate} onChange={(x) => setPersonal('willingToRelocate', x)} />
            </Field>
          )}
        </div>
      </Section>

      {/* 2. Education */}
      <Section
        step={2}
        title="Education"
        description="From school to your highest qualification."
        action={<AddButton label="Add" onClick={() => setForm({ ...form, education: [...form.education, newEducation()] })} />}
      >
        {form.education.length === 0 && <p className="text-sm text-slate-500">No education added yet.</p>}
        <div className="space-y-4">
          {form.education.map((e, i) => (
            <div key={e.id} className="rounded-lg border border-slate-200 p-4">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-sm font-medium text-slate-800">
                  {e.degree === 'Other' ? e.degreeText || 'Other qualification' : e.degree || `Education ${i + 1}`}
                </span>
                <RemoveButton label="Remove education" onClick={() => setForm({ ...form, education: form.education.filter((x) => x.id !== e.id) })} />
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Degree / qualification" required verify={v(`${e.id}.degree`)}>
                  <Select value={e.degree} options={options.degrees} onChange={(x) => setEdu(e.id, { degree: x ?? '' })} />
                </Field>
                {(e.degree === 'Other' || (e.degreeText && e.degreeText !== e.degree)) && (
                  <Field label={e.degree === 'Other' ? 'Degree name' : 'As written'} required={e.degree === 'Other'}>
                    <TextInput value={e.degreeText} onChange={(x) => setEdu(e.id, { degreeText: x || null })} />
                  </Field>
                )}
                <Field label={SCHOOL.has(e.degree) ? 'Stream (optional)' : 'Stream / subject'} required={!SCHOOL.has(e.degree)} verify={v(`${e.id}.stream`)}>
                  <Select value={e.stream} options={options.streams} onChange={(x) => setEdu(e.id, { stream: x })} />
                </Field>
                {e.stream === 'Other' && (
                  <Field label="Stream name" required>
                    <TextInput value={e.streamOther} onChange={(x) => setEdu(e.id, { streamOther: x || null })} />
                  </Field>
                )}
                <Field label={SCHOOL.has(e.degree) ? 'School / board' : 'University / institute'} required verify={v(`${e.id}.university`)}>
                  <TextInput value={e.university} onChange={(x) => setEdu(e.id, { university: x || null })} />
                </Field>
                {!SCHOOL.has(e.degree) && (
                  <>
                    <Field label="Affiliated to (university)" verify={v(`${e.id}.affiliatedTo`)}>
                      <TextInput value={e.affiliatedTo} onChange={(x) => setEdu(e.id, { affiliatedTo: x || null })} />
                    </Field>
                    <Field label="Institute category" verify={v(`${e.id}.universityCategory`)}>
                      <Select value={e.universityCategory} options={options.instituteCategories} onChange={(x) => setEdu(e.id, { universityCategory: x })} />
                    </Field>
                    <Field label="Specialization" verify={v(`${e.id}.specialization`)}>
                      <TextInput value={e.specialization} onChange={(x) => setEdu(e.id, { specialization: x || null })} maxLength={100} />
                    </Field>
                  </>
                )}
                <Field label="Start year" verify={v(`${e.id}.startYear`)}>
                  <TextInput inputMode="numeric" value={e.startYear} onChange={(x) => setEdu(e.id, { startYear: toInt(x) })} maxLength={4} />
                </Field>
                <Field label={e.currentlyPursuing ? 'Expected year' : 'Passing year'} required verify={v(`${e.id}.graduationYear`)}>
                  <TextInput inputMode="numeric" value={e.graduationYear} onChange={(x) => setEdu(e.id, { graduationYear: toInt(x) })} maxLength={4} />
                </Field>
                <Field label="Marks / CGPA" verify={v(`${e.id}.marksOrCgpa`)}>
                  <div className="flex gap-2">
                    <input
                      className="input-field"
                      inputMode="decimal"
                      value={e.marksOrCgpa?.value ?? ''}
                      onChange={(ev) => {
                        const value = toFloat(ev.target.value)
                        setEdu(e.id, { marksOrCgpa: value == null ? null : { value, scale: e.marksOrCgpa?.scale ?? (value <= 10 ? '10' : '100') } })
                      }}
                    />
                    <select
                      className="input-field w-28"
                      value={e.marksOrCgpa?.scale ?? '100'}
                      onChange={(ev) =>
                        e.marksOrCgpa && setEdu(e.id, { marksOrCgpa: { ...e.marksOrCgpa, scale: ev.target.value as '10' | '100' | '4' | '5' } })
                      }
                    >
                      <option value="100">% (of 100)</option>
                      <option value="10">CGPA /10</option>
                      <option value="4">GPA /4</option>
                      <option value="5">GPA /5</option>
                    </select>
                  </div>
                </Field>
                <label className="flex items-center gap-2 self-end pb-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-indigo-600"
                    checked={e.currentlyPursuing}
                    onChange={(ev) => setEdu(e.id, { currentlyPursuing: ev.target.checked })}
                  />
                  Currently pursuing
                </label>
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* 3. Experience */}
      <Section
        step={3}
        title="Work experience"
        description={
          computed?.totalExperience != null
            ? `Total experience: ${computed.totalExperience} years (internships not counted). Optional section.`
            : 'Optional: leave empty if you are a fresher.'
        }
        action={<AddButton label="Add" onClick={() => setForm({ ...form, experience: [...form.experience, newExperience()] })} />}
      >
        {form.experience.length === 0 && <p className="text-sm text-slate-500">No work experience added.</p>}
        <div className="space-y-4">
          {form.experience.map((x, i) => {
            const years = durationYears(x)
            return (
              <div key={x.id} className="rounded-lg border border-slate-200 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-800">
                    {x.jobTitle || `Job ${i + 1}`}
                    {x.organization ? <span className="font-normal text-slate-500"> · {x.organization}</span> : null}
                    {years != null && <span className="ml-2 text-xs font-normal text-slate-400">{years} yrs</span>}
                  </span>
                  <RemoveButton label="Remove job" onClick={() => setForm({ ...form, experience: form.experience.filter((y) => y.id !== x.id) })} />
                </div>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label="Job title / designation" verify={v(`${x.id}.jobTitle`)}>
                    <TextInput value={x.jobTitle} onChange={(val) => setExp(x.id, { jobTitle: val || null })} />
                  </Field>
                  <Field label="Organization" verify={v(`${x.id}.organization`)}>
                    <TextInput value={x.organization} onChange={(val) => setExp(x.id, { organization: val || null })} />
                  </Field>
                  <Field label="Sector" verify={v(`${x.id}.sector`)}>
                    <Select value={x.sector} options={options.sectors} onChange={(val) => setExp(x.id, { sector: val })} />
                  </Field>
                  <Field label="Employment type" verify={v(`${x.id}.employmentType`)}>
                    <Select value={x.employmentType} options={options.employmentTypes} onChange={(val) => setExp(x.id, { employmentType: val })} />
                  </Field>
                  <Field label="Start (month)" verify={v(`${x.id}.startDate`)}>
                    <TextInput type="month" value={x.startDate?.length === 4 ? `${x.startDate}-01` : x.startDate} onChange={(val) => setExp(x.id, { startDate: val || null })} />
                  </Field>
                  <Field label="End (month)" verify={v(`${x.id}.endDate`)}>
                    {x.isCurrentJob ? (
                      <div className="input-field bg-slate-50 text-slate-500">Present</div>
                    ) : (
                      <TextInput type="month" value={x.endDate?.length === 4 ? `${x.endDate}-12` : x.endDate} onChange={(val) => setExp(x.id, { endDate: val || null })} />
                    )}
                  </Field>
                  <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2 lg:col-span-3">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-indigo-600"
                      checked={x.isCurrentJob}
                      onChange={(ev) => setExp(x.id, { isCurrentJob: ev.target.checked, endDate: ev.target.checked ? null : x.endDate })}
                    />
                    I currently work here
                  </label>
                  <Field label="Key responsibilities" verify={v(`${x.id}.responsibilities`)} className="sm:col-span-2 lg:col-span-3" hint={`${(x.responsibilities ?? '').length}/500`}>
                    <textarea
                      className="input-field"
                      rows={2}
                      maxLength={500}
                      value={x.responsibilities ?? ''}
                      onChange={(ev) => setExp(x.id, { responsibilities: ev.target.value || null })}
                    />
                  </Field>
                </div>
              </div>
            )
          })}
        </div>
      </Section>

      {/* 4. Eligibility (manual only) */}
      <Section step={4} title="Eligibility details" description="Used for reservations and age relaxation. Always filled by you.">
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Category" required className="sm:col-span-2">
            <div className="flex flex-wrap items-center gap-4 pt-1.5">
              {options.categories.map((c) => (
                <label key={c} className="inline-flex items-center gap-1.5 text-sm text-slate-700">
                  <input
                    type="radio"
                    name="category"
                    className="h-4 w-4 accent-indigo-600"
                    checked={form.eligibility.category === c}
                    onChange={() => setElig({ category: c })}
                  />
                  {c === 'UR' ? 'UR (General)' : c}
                </label>
              ))}
            </div>
            {suggestedCategory && form.eligibility.category !== suggestedCategory && (
              <span className="mt-2 flex items-center gap-1.5 text-xs text-slate-600">
                <Lightbulb className="h-3.5 w-3.5 text-amber-500" />
                Your resume says <strong>{suggestedCategory}</strong>.
                <button type="button" className="font-medium text-indigo-700 hover:underline" onClick={() => setElig({ category: suggestedCategory })}>
                  Use it
                </button>
              </span>
            )}
          </Field>
          <Field label="Person with disability (PwD)?">
            <YesNo
              name="pwd"
              value={form.eligibility.pwdStatus?.isPwd ?? null}
              onChange={(val) => setElig({ pwdStatus: val ? { isPwd: true, pwdType: form.eligibility.pwdStatus?.pwdType } : { isPwd: false } })}
            />
          </Field>
          {form.eligibility.pwdStatus?.isPwd && (
            <Field label="Type of disability">
              <TextInput
                value={form.eligibility.pwdStatus?.pwdType}
                onChange={(val) => setElig({ pwdStatus: { isPwd: true, pwdType: val } })}
                placeholder="e.g. Low Vision (LV)"
              />
            </Field>
          )}
          <Field label="Ex-serviceman / woman?">
            <YesNo name="exsm" value={form.eligibility.isExServiceman} onChange={(val) => setElig({ isExServiceman: val })} />
          </Field>
          {form.eligibility.isExServiceman && (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Service from">
                <TextInput type="date" value={form.eligibility.serviceStartDate} onChange={(val) => setElig({ serviceStartDate: val || null })} />
              </Field>
              <Field label="Service to">
                <TextInput type="date" value={form.eligibility.serviceEndDate} onChange={(val) => setElig({ serviceEndDate: val || null })} />
              </Field>
            </div>
          )}
          <Field label="Government servant?">
            <YesNo name="govt" value={form.eligibility.isGovernmentServant} onChange={(val) => setElig({ isGovernmentServant: val })} />
          </Field>
          {form.eligibility.isGovernmentServant && (
            <Field label="Department">
              <TextInput value={form.eligibility.governmentDepartment} onChange={(val) => setElig({ governmentDepartment: val || null })} />
            </Field>
          )}
          <Field label="Widow / widower?">
            <YesNo name="widow" value={form.eligibility.isWidow} onChange={(val) => setElig({ isWidow: val })} />
          </Field>
        </div>
      </Section>

      {/* 5. Languages & skills */}
      <Section step={5} title="Languages, skills and certifications">
        <div className="space-y-6">
          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="label-text mb-0 flex items-center">
                Languages known
                {v('languagesAndSkills.languages') && (
                  <span className="ml-1.5 rounded bg-amber-50 px-1 text-[10px] font-medium text-amber-700 ring-1 ring-amber-200">Check</span>
                )}
              </span>
              <AddButton label="Language" onClick={() => setLS({ languages: [...ls.languages, { language: '', proficiency: null }] })} disabled={ls.languages.length >= 10} />
            </div>
            <div className="space-y-2">
              {ls.languages.map((l, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input
                    className="input-field"
                    placeholder="Language"
                    value={l.language}
                    onChange={(e) => setLS({ languages: ls.languages.map((x, j) => (j === i ? { ...x, language: e.target.value } : x)) })}
                  />
                  <div className="w-48 shrink-0">
                    <Select
                      value={l.proficiency}
                      options={options.proficiency}
                      placeholder="Proficiency"
                      onChange={(val) => setLS({ languages: ls.languages.map((x, j) => (j === i ? { ...x, proficiency: val } : x)) })}
                    />
                  </div>
                  <RemoveButton label="Remove language" onClick={() => setLS({ languages: ls.languages.filter((_, j) => j !== i) })} />
                </div>
              ))}
            </div>
          </div>

          <div>
            <span className="label-text flex items-center">
              Skills <span className="ml-1 font-normal text-slate-400">({ls.skills.length}/20)</span>
              {v('languagesAndSkills.skills') && (
                <span className="ml-1.5 rounded bg-amber-50 px-1 text-[10px] font-medium text-amber-700 ring-1 ring-amber-200">Check</span>
              )}
            </span>
            <div className="flex flex-wrap gap-1.5">
              {ls.skills.map((s) => (
                <span key={s} className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">
                  {s}
                  <button type="button" className="text-slate-400 hover:text-rose-600" onClick={() => setLS({ skills: ls.skills.filter((x) => x !== s) })} aria-label={`Remove ${s}`}>
                    ×
                  </button>
                </span>
              ))}
            </div>
            <input
              className="input-field mt-2"
              placeholder="Type a skill and press Enter"
              value={skillDraft}
              disabled={ls.skills.length >= 20}
              onChange={(e) => setSkillDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ',') {
                  e.preventDefault()
                  const s = skillDraft.trim()
                  if (s && !ls.skills.some((x) => x.toLowerCase() === s.toLowerCase())) setLS({ skills: [...ls.skills, s] })
                  setSkillDraft('')
                }
              }}
            />
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="label-text mb-0">Professional certifications</span>
              <AddButton label="Certification" onClick={() => setLS({ certifications: [...ls.certifications, { name: '', issuingOrganization: null, issueYear: null, expiryYear: null }] })} />
            </div>
            <div className="space-y-2">
              {ls.certifications.map((c, i) => {
                const upd = (patch: Partial<typeof c>) => setLS({ certifications: ls.certifications.map((x, j) => (j === i ? { ...x, ...patch } : x)) })
                return (
                  <div key={i} className="grid grid-cols-[1fr_1fr_5rem_5rem_auto] items-center gap-2">
                    <input className="input-field" placeholder="Certificate name" value={c.name} onChange={(e) => upd({ name: e.target.value })} />
                    <input className="input-field" placeholder="Issued by" value={c.issuingOrganization ?? ''} onChange={(e) => upd({ issuingOrganization: e.target.value || null })} />
                    <input className="input-field" placeholder="Year" inputMode="numeric" maxLength={4} value={c.issueYear ?? ''} onChange={(e) => upd({ issueYear: toInt(e.target.value) })} />
                    <input className="input-field" placeholder="Expiry" inputMode="numeric" maxLength={4} value={c.expiryYear ?? ''} onChange={(e) => upd({ expiryYear: toInt(e.target.value) })} />
                    <RemoveButton label="Remove certification" onClick={() => setLS({ certifications: ls.certifications.filter((_, j) => j !== i) })} />
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      </Section>

      {/* 6. Additional */}
      <Section step={6} title="Exams and additional qualifications" description="All optional.">
        <div className="space-y-5">
          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="label-text mb-0">Competitive exams qualified (NET, GATE, SET, …)</span>
              <AddButton label="Exam" onClick={() => setAQ({ competitiveExams: [...aq.competitiveExams, { name: '', year: null, scoreOrRank: null }] })} />
            </div>
            <div className="space-y-2">
              {aq.competitiveExams.map((x, i) => {
                const upd = (patch: Partial<typeof x>) => setAQ({ competitiveExams: aq.competitiveExams.map((y, j) => (j === i ? { ...y, ...patch } : y)) })
                return (
                  <div key={i} className="grid grid-cols-[1fr_5rem_1fr_auto] items-center gap-2">
                    <input className="input-field" placeholder="Exam" value={x.name} onChange={(e) => upd({ name: e.target.value })} />
                    <input className="input-field" placeholder="Year" inputMode="numeric" maxLength={4} value={x.year ?? ''} onChange={(e) => upd({ year: toInt(e.target.value) })} />
                    <input className="input-field" placeholder="Score / rank" value={x.scoreOrRank ?? ''} onChange={(e) => upd({ scoreOrRank: e.target.value || null })} />
                    <RemoveButton label="Remove exam" onClick={() => setAQ({ competitiveExams: aq.competitiveExams.filter((_, j) => j !== i) })} />
                  </div>
                )
              })}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Research publications" verify={v('additionalQualifications.publications')} hint="One per line">
              <LinesInput value={aq.publications} onChange={(val) => setAQ({ publications: val })} />
            </Field>
            <Field label="Awards and scholarships" verify={v('additionalQualifications.awards')} hint="One per line">
              <LinesInput value={aq.awards} onChange={(val) => setAQ({ awards: val })} />
            </Field>
            <Field label="Professional affiliations" verify={v('additionalQualifications.affiliations')} hint="One per line">
              <LinesInput value={aq.affiliations} onChange={(val) => setAQ({ affiliations: val })} />
            </Field>
            <Field label="Patents" verify={v('additionalQualifications.patents')} hint="One per line">
              <LinesInput value={aq.patents} onChange={(val) => setAQ({ patents: val })} />
            </Field>
            <Field label="Additional information" className="sm:col-span-2" hint={`${(aq.additionalInfo ?? '').length}/1000`}>
              <textarea
                className="input-field"
                rows={2}
                maxLength={1000}
                value={aq.additionalInfo ?? ''}
                onChange={(e) => setAQ({ additionalInfo: e.target.value || null })}
              />
            </Field>
          </div>
        </div>
      </Section>

      {/* Summary */}
      <div className="card grid gap-3 p-5 text-sm sm:grid-cols-3">
        <div>
          <span className="block text-xs text-slate-500">Age</span>
          <span className="font-medium text-slate-900">{computed?.age != null ? `${computed.age} years` : '—'}</span>
        </div>
        <div>
          <span className="block text-xs text-slate-500">Highest qualification</span>
          <span className="font-medium text-slate-900">{computed?.highestQualification ?? '—'}</span>
        </div>
        <div>
          <span className="block text-xs text-slate-500">Total experience</span>
          <span className="font-medium text-slate-900">{computed?.totalExperience != null ? `${computed.totalExperience} years` : '—'}</span>
        </div>
      </div>

      {/* Save bar */}
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <span className="text-sm text-slate-600">
            {savedAt ? (
              <span className="inline-flex items-center gap-1.5 text-emerald-700">
                <CheckCircle2 className="h-4 w-4" /> Profile saved
              </span>
            ) : verify.size > 0 ? (
              `${verify.size} field${verify.size === 1 ? '' : 's'} to check`
            ) : (
              'Review your details, then save.'
            )}
          </span>
          <button type="button" className="btn-accent" onClick={save} disabled={saving || profileId == null}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save profile
          </button>
        </div>
      </div>
    </div>
  )
}
