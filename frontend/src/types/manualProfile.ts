// Types for the step-by-step manual entry form (/profile/manual). It is stored in
// `who_i_am.manual_details` through /api/profiles, next to the resume form in `who_i_am.details`.

export type MatchMode = 'cv_only' | 'manual_only' | 'hybrid'

/** Flat candidate facts derived from the form (backend schemas.ProfileWhoIAm). */
export interface ProfileWhoIAm {
  highest_degree: string
  degrees: string[]
  subjects: string[]
  marks_percent: number | null
  exams: string[]
  has_phd: boolean
  experience_years: number
  dob: string | null
  age_years: number | null
  category: string
  is_pwbd: boolean
  skills: string[]
  manual_details?: ManualProfile | null
}

/** Preferences (backend schemas.ProfileWhatIWant). */
export interface ProfileWhatIWant {
  job_types: string[]
  preferred_states: string[]
  min_pay_level: number | null
  keywords: string[]
}

/** A profile as returned by GET /api/profiles/{id}. */
export interface FullProfile {
  id: number
  name: string
  mode: MatchMode
  is_default: boolean
  has_form: boolean
  who_i_am: ProfileWhoIAm
  what_i_want: ProfileWhatIWant
}

export const OTHER = 'other'

/** A pop-up menu choice. `value` is the option label, or OTHER with the user's own text in `otherText`. */
export interface Choice {
  value: string
  otherText?: string
}

export type Pick = Choice | null

export interface EducationEntry {
  id: string
  level: Pick
  degree: Pick
  board: Pick
  streams: Choice[]
  specialisation: Pick
  institute: Pick
  instituteCategory: Pick
  mode: Pick
  year: string
  resultStatus: Pick
  marksScale: Pick
  marks: string
  division: Pick
  conversionNote: string
}

export interface GovtServiceDetails {
  orgType: Pick
  payLevel: Pick
  group: Pick
  heldOn: Pick
}

export interface ExperienceEntry {
  id: string
  title: Pick
  organisation: Pick
  sector: Pick
  employmentType: Pick
  /** YYYY-MM */
  start: string
  end: string
  current: boolean
  responsibilities: string
  govt: GovtServiceDetails
}

export interface ExamEntry {
  id: string
  exam: Pick
  result: Pick
  subject: Pick
  state: Pick
  year: string
  score: string
  validUntil: string
}

export interface LanguageEntry {
  id: string
  language: Pick
  read: boolean
  write: boolean
  speak: boolean
  level: Pick
  studiedUpTo: Pick
}

export interface CertificationEntry {
  id: string
  name: Pick
  issuer: string
  year: string
}

export interface PublicationEntry {
  id: string
  title: string
  venue: string
  year: string
  type: Pick
  indexing: Pick
  role: Pick
  link: string
}

export interface AwardEntry {
  id: string
  name: Pick
  type: Pick
  level: Pick
  issuer: string
  year: string
}

export interface MembershipEntry {
  id: string
  organisation: Pick
  type: Pick
  since: string
}

export interface PatentEntry {
  id: string
  title: string
  number: string
  jurisdiction: Pick
  status: Pick
  role: Pick
  year: string
}

export interface ManualProfile {
  version: 1
  personal: {
    fullName: string
    email: string
    phone: string
    /** YYYY-MM-DD */
    dob: string
    gender: Pick
    state: Pick
    city: Pick
    relocate: Pick
  }
  education: EducationEntry[]
  experienceStatus: Pick
  experience: ExperienceEntry[]
  eligibility: {
    category: Pick
    certificateList: Pick
    certificateState: Pick
    pwdCertificate: Pick
    pwdTypes: Choice[]
    pwdPercent: string
    needsScribe: Pick
    exService: Pick
    serviceFrom: string
    serviceTo: string
    rankAtRelease: string
    maritalStatus: Pick
    govtEmployee: Pick
    specialCategories: Choice[]
    domicile: Pick
    nationality: Pick
  }
  exams: ExamEntry[]
  languages: LanguageEntry[]
  typing: {
    english: Pick
    hindi: Pick
    other: string
    shorthandEnglish: Pick
    shorthandHindi: Pick
    shorthandOther: string
    hasCertificate: Pick
  }
  certifications: CertificationEntry[]
  skills: Choice[]
  publications: PublicationEntry[]
  awards: AwardEntry[]
  memberships: MembershipEntry[]
  patents: PatentEntry[]
  activities: {
    ncc: Pick
    nss: Pick
    sportsLevel: Pick
    sport: Pick
  }
  additionalInfo: string
  preferences: {
    matchMode: MatchMode
    jobCategories: Choice[]
    sectors: Choice[]
    states: Choice[]
    minPayLevel: Pick
    salaryBand: Pick
    salaryMin: string
    salaryMax: string
    jobTypes: Choice[]
    deputation: Pick
  }
}
