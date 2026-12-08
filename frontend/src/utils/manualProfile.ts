import {
  ALL_INDIA,
  CATEGORIES,
  DEGREES_BY_LEVEL,
  EXAM_RESULTS,
  EXPERIENCE_STATUS_EXPERIENCED,
  JOB_CATEGORIES,
  LEVEL_10TH,
  LEVEL_12TH,
  MARKS_SCALES,
  MIN_PAY_LEVELS,
  PREFERRED_SECTORS,
  PWD_BENCHMARK,
  QUALIFICATION_LEVELS,
  RESULT_COMPLETED,
  SCALE_DIVISION,
  findOption,
} from '../data/profileOptions'
import {
  OTHER,
  type ProfileWhatIWant,
  type ProfileWhoIAm,
  type Choice,
  type EducationEntry,
  type ExamEntry,
  type ExperienceEntry,
  type ManualProfile,
  type Pick,
} from '../types/manualProfile'

// Mirrors DEGREE_RANK in backend/app/eligibility/taxonomy.py
const DEGREE_RANK: Record<string, number> = {
  '10th': 1, '12th': 2, ITI: 2, Diploma: 3,
  "Bachelor's": 4, 'B.A.': 4, 'B.Com.': 4, BBA: 4, BCA: 4, 'B.Sc.': 4, 'LL.B.': 4, 'B.E./B.Tech.': 4,
  "Master's": 5, 'M.A.': 5, 'M.Com.': 5, MBA: 5, MCA: 5, 'M.Sc.': 5, 'M.E./M.Tech.': 5,
  'Ph.D.': 6,
}

export const STEPS = [
  'Personal',
  'Education',
  'Experience',
  'Category & Eligibility',
  'Exams & Skills',
  'Achievements',
  'Preferences',
  'Review & Save',
] as const

export type Errors = Record<string, string>

export const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`

export function choiceText(c: Pick | undefined): string {
  if (!c) return ''
  return c.value === OTHER ? (c.otherText ?? '').trim() : c.value
}

export const is = (c: Pick | undefined, label: string) => c?.value === label

export function emptyEducation(): EducationEntry {
  return {
    id: newId(), level: null, degree: null, board: null, streams: [], specialisation: null, institute: null,
    instituteCategory: null, mode: null, year: '', resultStatus: null, marksScale: null, marks: '',
    division: null, conversionNote: '',
  }
}

export function emptyExperience(): ExperienceEntry {
  return {
    id: newId(), title: null, organisation: null, sector: null, employmentType: null, start: '', end: '',
    current: false, responsibilities: '', govt: { orgType: null, payLevel: null, group: null, heldOn: null },
  }
}

export function emptyExam(): ExamEntry {
  return { id: newId(), exam: null, result: null, subject: null, state: null, year: '', score: '', validUntil: '' }
}

export function emptyManualProfile(): ManualProfile {
  return {
    version: 1,
    personal: { fullName: '', email: '', phone: '', dob: '', gender: null, state: null, city: null, relocate: null },
    education: [emptyEducation()],
    experienceStatus: null,
    experience: [],
    eligibility: {
      category: null, certificateList: null, certificateState: null, pwdCertificate: { value: 'No' }, pwdTypes: [],
      pwdPercent: '', needsScribe: null, exService: { value: 'Not applicable' }, serviceFrom: '', serviceTo: '',
      rankAtRelease: '', maritalStatus: null, govtEmployee: null, specialCategories: [], domicile: null,
      nationality: { value: 'Indian' },
    },
    exams: [],
    languages: [],
    typing: { english: null, hindi: null, other: '', shorthandEnglish: null, shorthandHindi: null, shorthandOther: '', hasCertificate: null },
    certifications: [],
    skills: [],
    publications: [],
    awards: [],
    memberships: [],
    patents: [],
    activities: { ncc: null, nss: null, sportsLevel: null, sport: null },
    additionalInfo: '',
    preferences: {
      matchMode: 'manual_only', jobCategories: [], sectors: [], states: [], minPayLevel: null, salaryBand: null,
      salaryMin: '', salaryMax: '', jobTypes: [], deputation: null,
    },
  }
}

// ---------------------------------------------------------------------------
// Dates and derived values
// ---------------------------------------------------------------------------

const todayIso = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const thisMonth = () => todayIso().slice(0, 7)

export function ageFromDob(dob: string): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dob)) return null
  const [y, m, d] = dob.split('-').map(Number)
  const now = new Date()
  let age = now.getFullYear() - y
  if (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d)) age -= 1
  return age
}

const monthIndex = (ym: string) => {
  const [y, m] = ym.split('-').map(Number)
  return y * 12 + (m - 1)
}

/** Total experience in years; overlapping jobs are counted once. */
export function totalExperienceYears(entries: ExperienceEntry[]): number {
  const spans = entries
    .filter((e) => /^\d{4}-\d{2}$/.test(e.start) && (e.current || /^\d{4}-\d{2}$/.test(e.end)))
    .map((e) => [monthIndex(e.start), monthIndex(e.current ? thisMonth() : e.end) + 1] as const)
    .filter(([s, end]) => end > s)
    .sort((a, b) => a[0] - b[0])
  let months = 0
  let curStart = -1
  let curEnd = -1
  for (const [s, end] of spans) {
    if (s > curEnd) {
      months += curEnd - curStart
      curStart = s
      curEnd = end
    } else {
      curEnd = Math.max(curEnd, end)
    }
  }
  months += curEnd - curStart
  return Math.round((months / 12) * 10) / 10
}

export function entryDurationYears(e: ExperienceEntry): number | null {
  if (!/^\d{4}-\d{2}$/.test(e.start)) return null
  const end = e.current ? thisMonth() : e.end
  if (!/^\d{4}-\d{2}$/.test(end)) return null
  const months = monthIndex(end) - monthIndex(e.start) + 1
  return months > 0 ? Math.round((months / 12) * 10) / 10 : null
}

const degreeKey = (e: EducationEntry): string | undefined => {
  const level = choiceText(e.level)
  const fromDegree = e.degree && e.degree.value !== OTHER ? findOption(DEGREES_BY_LEVEL[level] ?? [], e.degree.value)?.key : undefined
  return fromDegree ?? findOption(QUALIFICATION_LEVELS, level)?.key
}

/** Marks as a percentage; null when only a division is known. CGPA/10 uses the common ×9.5 rule. */
export function marksPercent(e: EducationEntry): { value: number | null; estimated: boolean } {
  const scale = findOption(MARKS_SCALES, e.marksScale?.value)?.key
  const n = parseFloat(e.marks)
  if (!scale || Number.isNaN(n)) return { value: null, estimated: false }
  if (scale === '100') return { value: n, estimated: false }
  const pct = scale === '10' ? n * 9.5 : (n / Number(scale)) * 100
  return { value: Math.min(100, Math.round(pct * 10) / 10), estimated: true }
}

const completed = (m: ManualProfile) => m.education.filter((e) => is(e.resultStatus, RESULT_COMPLETED))

function highestCompleted(m: ManualProfile): EducationEntry | undefined {
  return completed(m)
    .filter((e) => degreeKey(e))
    .sort((a, b) => (DEGREE_RANK[degreeKey(b)!] ?? 0) - (DEGREE_RANK[degreeKey(a)!] ?? 0) || Number(b.year) - Number(a.year))[0]
}

export function examKeys(exams: ExamEntry[]): string[] {
  const keys = exams
    .map((x) => {
      const exam = choiceText(x.exam)
      if (!exam) return undefined
      const results = EXAM_RESULTS[exam]
      if (!results) return is(x.result, 'Qualified') ? exam : undefined
      return findOption(results, x.result?.value)?.key
    })
    .filter((k): k is string => !!k)
  return [...new Set(keys)]
}

export function toWhoIAm(m: ManualProfile): ProfileWhoIAm {
  const done = completed(m)
  const keys = [...new Set(done.map(degreeKey).filter((k): k is string => !!k))]
  const top = highestCompleted(m)
  const subjects = done
    .filter((e) => !is(e.level, LEVEL_10TH) && !is(e.level, LEVEL_12TH))
    .flatMap((e) => e.streams.map(choiceText))
    .filter(Boolean)
  const categoryKey = findOption(CATEGORIES, m.eligibility.category?.value)?.key ?? 'UR'
  return {
    highest_degree: top ? degreeKey(top)! : '',
    degrees: keys,
    subjects: [...new Set(subjects)],
    marks_percent: top ? marksPercent(top).value : null,
    exams: examKeys(m.exams),
    has_phd: keys.includes('Ph.D.'),
    experience_years: totalExperienceYears(m.experience),
    dob: m.personal.dob || null,
    age_years: ageFromDob(m.personal.dob),
    category: categoryKey,
    is_pwbd: is(m.eligibility.pwdCertificate, PWD_BENCHMARK),
    skills: m.skills.map(choiceText).filter(Boolean),
    manual_details: m,
  }
}

export function toWhatIWant(m: ManualProfile, base?: ProfileWhatIWant): ProfileWhatIWant {
  const p = m.preferences
  const tags = [
    ...p.jobCategories.map((c) => (c.value === OTHER ? choiceText(c).toLowerCase() : findOption(JOB_CATEGORIES, c.value)?.tag)),
    ...p.sectors.map((c) => findOption(PREFERRED_SECTORS, c.value)?.tag),
  ].filter((t): t is string => !!t)
  const states = p.states.some((s) => is(s, ALL_INDIA))
    ? []
    : p.states.map((s) => choiceText(s).replace(/\s*\(NCT\)$/, '')).filter(Boolean)
  const level = findOption(MIN_PAY_LEVELS, p.minPayLevel?.value)?.key
  return {
    job_types: [...new Set(tags)],
    preferred_states: states,
    min_pay_level: level ? Number(level) : null,
    keywords: base?.keywords ?? [],
  }
}

// ---------------------------------------------------------------------------
// Validation (blocking errors) and warnings (shown, not blocking)
// ---------------------------------------------------------------------------

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const PHONE_RE = /^[6-9]\d{9}$/
const NAME_RE = /^[A-Za-z][A-Za-z .'-]{2,99}$/
const YEAR_RE = /^\d{4}$/

const needsChoice = (c: Pick, errors: Errors, key: string, msg: string) => {
  if (!c || (c.value === OTHER && !(c.otherText ?? '').trim())) errors[key] = msg
}

export function validateStep(step: number, m: ManualProfile): Errors {
  const errors: Errors = {}
  const nowYear = new Date().getFullYear()

  if (step === 0) {
    const p = m.personal
    if (!NAME_RE.test(p.fullName.trim())) errors['personal.fullName'] = 'Enter your full name (letters, at least 3 characters).'
    if (!EMAIL_RE.test(p.email.trim())) errors['personal.email'] = 'Enter a valid email address.'
    if (!PHONE_RE.test(p.phone.trim())) errors['personal.phone'] = 'Enter a 10-digit Indian mobile number.'
    const age = ageFromDob(p.dob)
    if (age === null || p.dob > todayIso()) errors['personal.dob'] = 'Enter your date of birth.'
    else if (age < 14 || age > 80) errors['personal.dob'] = 'Check the date of birth: age must be between 14 and 80.'
    needsChoice(p.gender, errors, 'personal.gender', 'Select your gender.')
  }

  if (step === 1) {
    if (m.education.length === 0) errors['education'] = 'Add at least one qualification.'
    m.education.forEach((e, i) => {
      const k = `education.${i}`
      needsChoice(e.level, errors, `${k}.level`, 'Select the qualification level.')
      needsChoice(e.degree, errors, `${k}.degree`, 'Select the degree / qualification.')
      const isSchool = is(e.level, LEVEL_10TH) || is(e.level, LEVEL_12TH)
      if (!is(e.level, LEVEL_10TH) && e.streams.length === 0) errors[`${k}.streams`] = 'Select at least one subject / stream.'
      if (isSchool) needsChoice(e.board, errors, `${k}.board`, 'Select the board.')
      else needsChoice(e.institute, errors, `${k}.institute`, 'Select or type your university / institute.')
      needsChoice(e.resultStatus, errors, `${k}.resultStatus`, 'Select the result status.')
      if (!YEAR_RE.test(e.year)) errors[`${k}.year`] = 'Select the year.'
      else if (is(e.resultStatus, RESULT_COMPLETED) && Number(e.year) > nowYear) errors[`${k}.year`] = 'A completed qualification cannot have a future year.'
      if (e.marksScale && !is(e.marksScale, SCALE_DIVISION) && e.marks.trim()) {
        const max = Number(findOption(MARKS_SCALES, e.marksScale.value)?.key)
        const n = parseFloat(e.marks)
        if (Number.isNaN(n) || n < 0 || n > max) errors[`${k}.marks`] = `Enter a value between 0 and ${max}.`
      }
    })
  }

  if (step === 2) {
    needsChoice(m.experienceStatus, errors, 'experienceStatus', 'Select your experience status.')
    if (is(m.experienceStatus, EXPERIENCE_STATUS_EXPERIENCED) && m.experience.length === 0) {
      errors['experience'] = 'Add at least one job, or change your experience status.'
    }
    m.experience.forEach((e, i) => {
      const k = `experience.${i}`
      needsChoice(e.title, errors, `${k}.title`, 'Select or type the job title.')
      needsChoice(e.organisation, errors, `${k}.organisation`, 'Select or type the organisation.')
      if (!/^\d{4}-\d{2}$/.test(e.start)) errors[`${k}.start`] = 'Enter the start month.'
      else if (e.start > thisMonth()) errors[`${k}.start`] = 'The start month cannot be in the future.'
      if (!e.current) {
        if (!/^\d{4}-\d{2}$/.test(e.end)) errors[`${k}.end`] = 'Enter the end month, or tick "I currently work here".'
        else if (e.end > thisMonth()) errors[`${k}.end`] = 'The end month cannot be in the future.'
        else if (/^\d{4}-\d{2}$/.test(e.start) && e.end < e.start) errors[`${k}.end`] = 'The end month must be after the start month.'
      }
    })
  }

  if (step === 3) {
    const el = m.eligibility
    needsChoice(el.category, errors, 'eligibility.category', 'Select your category.')
    needsChoice(el.nationality, errors, 'eligibility.nationality', 'Select your nationality.')
    if (is(el.pwdCertificate, PWD_BENCHMARK) && el.pwdTypes.length === 0) errors['eligibility.pwdTypes'] = 'Select the type of disability.'
    if (el.pwdPercent.trim()) {
      const n = Number(el.pwdPercent)
      if (Number.isNaN(n) || n < 0 || n > 100) errors['eligibility.pwdPercent'] = 'Enter a percentage between 0 and 100.'
    }
    if (el.serviceFrom && el.serviceTo && el.serviceTo < el.serviceFrom) errors['eligibility.serviceTo'] = 'The release date must be after the enrolment date.'
  }

  if (step === 4) {
    m.exams.forEach((x, i) => {
      needsChoice(x.exam, errors, `exams.${i}.exam`, 'Select the exam.')
      needsChoice(x.result, errors, `exams.${i}.result`, 'Select the result.')
      if (x.year && !YEAR_RE.test(x.year)) errors[`exams.${i}.year`] = 'Enter a 4-digit year.'
    })
    m.languages.forEach((l, i) => needsChoice(l.language, errors, `languages.${i}.language`, 'Select the language.'))
    m.certifications.forEach((c, i) => needsChoice(c.name, errors, `certifications.${i}.name`, 'Select or type the certification.'))
  }

  if (step === 5) {
    m.publications.forEach((p, i) => {
      if (!p.title.trim()) errors[`publications.${i}.title`] = 'Enter the title.'
    })
    m.awards.forEach((a, i) => needsChoice(a.name, errors, `awards.${i}.name`, 'Select or type the award.'))
    m.memberships.forEach((a, i) => needsChoice(a.organisation, errors, `memberships.${i}.organisation`, 'Select or type the organisation.'))
    m.patents.forEach((p, i) => {
      if (!p.title.trim()) errors[`patents.${i}.title`] = 'Enter the title.'
    })
    if (m.additionalInfo.length > 1000) errors['additionalInfo'] = 'Keep this under 1,000 characters.'
  }

  if (step === 6) {
    const p = m.preferences
    const min = p.salaryMin ? Number(p.salaryMin) : null
    const max = p.salaryMax ? Number(p.salaryMax) : null
    if ((min !== null && (Number.isNaN(min) || min < 0)) || (max !== null && (Number.isNaN(max) || max < 0))) {
      errors['preferences.salary'] = 'Salary must be a positive number.'
    } else if (min !== null && max !== null && max < min) {
      errors['preferences.salary'] = 'The maximum salary must be at least the minimum.'
    }
  }

  return errors
}

export function validateAll(m: ManualProfile): { step: number; errors: Errors } | null {
  for (let s = 0; s < STEPS.length - 1; s++) {
    const errors = validateStep(s, m)
    if (Object.keys(errors).length) return { step: s, errors }
  }
  return null
}

export function warnings(m: ManualProfile): string[] {
  const out: string[] = []
  const age = ageFromDob(m.personal.dob)
  if (age !== null && (age < 18 || age > 70)) out.push(`Your age is ${age}. Most government posts need candidates aged 18 to 70.`)

  const dated = m.education
    .map((e) => ({ rank: DEGREE_RANK[degreeKey(e) ?? ''] ?? 0, year: Number(e.year), label: choiceText(e.degree) }))
    .filter((e) => e.rank && e.year)
  for (const a of dated) {
    for (const b of dated) {
      if (a.rank < b.rank && a.year > b.year) out.push(`${a.label} (${a.year}) is dated after ${b.label} (${b.year}). Check the years.`)
    }
  }

  const total = totalExperienceYears(m.experience)
  if (total > 50) out.push(`Total experience is ${total} years. Check the dates.`)

  const top = highestCompleted(m)
  if (top && marksPercent(top).estimated) {
    out.push(`Marks for ${choiceText(top.degree)} were converted to about ${marksPercent(top).value}% (CGPA × 9.5). If your university uses another formula, enter the percentage instead.`)
  }
  if (m.education.length && !completed(m).length) {
    out.push('None of your qualifications is marked "Completed", so eligibility checks will treat you as having no degree yet.')
  }
  if (is(m.eligibility.category, 'OBC (Non-Creamy Layer), state list only')) {
    out.push('A state-list OBC certificate is treated as General (UR) for central government jobs.')
  }
  return [...new Set(out)]
}

/** For the review screen and the save message: values the eligibility engine will use. */
export function derivedSummary(m: ManualProfile) {
  const who = toWhoIAm(m)
  return {
    age: who.age_years,
    highest: who.highest_degree || 'None completed',
    marks: who.marks_percent,
    experience: who.experience_years,
    exams: who.exams,
    category: who.category,
    pwbd: who.is_pwbd,
  }
}

export const draftKey = (profileId: number | null) => `jobRadar.manualDraft.${profileId ?? 'new'}`

/** Merge a stored draft/profile onto a fresh skeleton so fields added later get defaults. */
export function hydrate(raw: unknown): ManualProfile {
  const base = emptyManualProfile()
  if (!raw || typeof raw !== 'object') return base
  const r = raw as Partial<ManualProfile>
  return {
    ...base,
    ...r,
    version: 1,
    personal: { ...base.personal, ...r.personal },
    eligibility: { ...base.eligibility, ...r.eligibility },
    typing: { ...base.typing, ...r.typing },
    activities: { ...base.activities, ...r.activities },
    preferences: { ...base.preferences, ...r.preferences },
  }
}

export type { Choice }
