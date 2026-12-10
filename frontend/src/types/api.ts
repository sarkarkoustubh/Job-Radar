// Types for the Job Radar API. The profile form mirrors docs/PROFILE_FIELDS_SPEC.md (camelCase),
// produced by the backend's app/resume/form.py.

export interface HealthStatus {
  status: string
}

export interface ProfileSummary {
  id: number
  name: string
  mode: string
  is_default: boolean
  has_form: boolean
  updated_at: string | null
}

// --- the profile form -------------------------------------------------------

export interface PersonalInfo {
  fullName: string | null
  email: string | null
  phoneNumber: string | null
  dateOfBirth: string | null // YYYY-MM-DD
  gender: string | null // Male | Female | Other | PreferNotToSay
  currentCity: string | null
  state: string | null
  willingToRelocate: boolean | null
}

export interface Marks {
  value: number
  scale: '10' | '100' | '4' | '5'
}

export interface Education {
  id: string
  level: string
  degree: string
  degreeText: string | null
  stream: string | null
  streamOther: string | null
  university: string | null
  affiliatedTo: string | null
  universityCategory: string | null
  startYear: number | null
  graduationYear: number | null
  currentlyPursuing: boolean
  marksOrCgpa: Marks | null
  specialization: string | null
}

export interface Experience {
  id: string
  jobTitle: string | null
  organization: string | null
  sector: string | null
  employmentType: string | null
  startDate: string | null // YYYY-MM
  endDate: string | null
  isCurrentJob: boolean
  durationInYears: number | null
  responsibilities: string | null
}

export interface Eligibility {
  category: string | null
  pwdStatus: { isPwd?: boolean; pwdType?: string } | null
  isExServiceman: boolean | null
  serviceStartDate: string | null
  serviceEndDate: string | null
  isWidow: boolean | null
  isGovernmentServant: boolean | null
  governmentDepartment: string | null
}

export interface Language {
  language: string
  proficiency: string | null
}

export interface Certification {
  name: string
  issuingOrganization: string | null
  issueYear: number | null
  expiryYear: number | null
}

export interface Exam {
  name: string
  year: number | null
  scoreOrRank: string | null
}

export interface ProfileForm {
  personalInfo: PersonalInfo
  education: Education[]
  experience: Experience[]
  eligibility: Eligibility
  languagesAndSkills: {
    languages: Language[]
    certifications: Certification[]
    skills: string[]
  }
  additionalQualifications: {
    publications: string[]
    awards: string[]
    affiliations: string[]
    patents: string[]
    competitiveExams: Exam[]
    additionalInfo: string | null
  }
  computed: {
    age: number | null
    totalExperience: number | null
    highestQualification: string | null
  }
}

export type Confidence = 'high' | 'medium' | 'low'

export interface FormFill {
  form: ProfileForm
  confidence: Record<string, Confidence>
  needsVerification: string[]
  missingRequired: string[]
  suggestions: Record<string, string>
  warnings: string[]
}

export interface ResumeParseResult {
  fill: FormFill
  method: 'ai' | 'rules' | 'ai+rules' | 'none'
  text_chars: number
  is_scanned: boolean
  sources: Record<string, string>
  warnings: string[]
}

export interface FormOptions {
  degrees: string[]
  streams: string[]
  instituteCategories: string[]
  sectors: string[]
  employmentTypes: string[]
  proficiency: string[]
  categories: string[]
  acceptedFileTypes: string[]
}

export function emptyForm(): ProfileForm {
  return {
    personalInfo: {
      fullName: null, email: null, phoneNumber: null, dateOfBirth: null, gender: null,
      currentCity: null, state: null, willingToRelocate: null,
    },
    education: [],
    experience: [],
    eligibility: {
      category: null, pwdStatus: null, isExServiceman: null, serviceStartDate: null, serviceEndDate: null,
      isWidow: null, isGovernmentServant: null, governmentDepartment: null,
    },
    languagesAndSkills: { languages: [], certifications: [], skills: [] },
    additionalQualifications: {
      publications: [], awards: [], affiliations: [], patents: [], competitiveExams: [], additionalInfo: null,
    },
    computed: { age: null, totalExperience: null, highestQualification: null },
  }
}

// ---------------------------------------------------------------------------- job search

export interface Company {
  id: number
  name: string
  /** government: public sector, academic, UN · site: a job website · company: one employer's careers site */
  kind: 'government' | 'site' | 'company'
  platform: string
  careersUrl: string | null
  logoUrl: string | null
  industry: string | null
  hq: string | null
  custom: boolean
  selected: boolean
  status: 'new' | 'ok' | 'error'
  statusMessage: string | null
  jobCount: number
  lastFetchedAt: string | null
  /** Why its careers site cannot be read automatically; it is offered as a link instead. */
  linkOnly?: string | null
}

export interface SourceStatus {
  name: string
  companyId?: number
  board?: string
  ok: boolean
  message: string | null
  /** A careers site that cannot be read automatically: shown as a link to it. */
  linkOnly?: boolean
  careersUrl?: string | null
  jobCount?: number
  newJobs: number
  refreshed: boolean
}

export interface JobSummary {
  id: number
  title: string
  company: string
  companyId: number | null
  logoUrl: string | null
  location: string
  isRemote: boolean
  employmentType: string | null
  department: string | null
  experienceLevel: string | null
  salary: string | null
  url: string
  postedAt: string | null
  /** Last date to apply (YYYY-MM-DD), when the post gives one. */
  applyBy: string | null
  source: string
  snippet: string
  jobType: 'full-time' | 'part-time' | 'internship' | 'contract' | null
  experienceRange: string | null
  match: JobMatch | null
  /** official: read from the organisation's own site; verified: a third-party listing confirmed there. */
  verifyStatus: VerifyStatus
  verifyNote: string | null
  /** The official advertisement (often a PDF) or the organisation's own job page. */
  officialUrl: string | null
  officialSite: string | null
  applyUrl: string | null
  eligibility: EligibilityResult | null
  /** The same job on other sites (shown once). */
  alsoOn: { source: string; url: string; id: number }[]
}

export type VerifyStatus = 'official' | 'verified' | 'unconfirmed' | 'pending' | 'not_found' | 'error' | 'not_a_job'
export type EligibilityStatus = 'eligible' | 'check' | 'not_eligible' | 'unknown' | 'pending' | 'no_profile' | 'closed'

export interface EligibilityCheck {
  key: 'age' | 'qualification' | 'marks' | 'experience' | 'exams' | 'gender'
  label: string
  status: 'pass' | 'fail' | 'partial' | 'check'
  required: string
  yours: string
  /** The advertisement's own words. */
  quote: string | null
}

/** Eligibility worked out from the official advertisement. */
export interface EligibilityResult {
  status: EligibilityStatus
  summary: string
  post?: string | null
  checks?: EligibilityCheck[]
  posts?: { name: string | null; status: EligibilityStatus }[]
}

export interface JobMatch {
  score: number
  label: string
  matchedSkills: string[]
  missingSkills: string[]
  niceToHaveMissing: string[]
  notes: string[]
  basis: 'full' | 'title'
  parts: Partial<Record<'skills' | 'role' | 'experience' | 'education' | 'location', number>>
}

export interface JobDetail extends JobSummary {
  description: string
  /** Text read from the official advertisement. */
  officialText?: string | null
  detailError?: string
  skillsAsked?: string[]
  niceToHave?: string[]
}

export interface JobInsightSection {
  key: 'responsibilities' | 'requirements' | 'niceToHave' | 'perks'
  title: string
  points: string[]
}

/** Key points of a job and advice for the user's profile (GET /api/jobs/{id}/insights). */
export interface JobInsights {
  summary: string
  sections: JobInsightSection[]
  strengths: string[]
  gaps: { point: string; suggestion: string }[]
  resumeTips: string[]
  keywords: string[]
  hasDescription: boolean
  enhanced: boolean
}

export type SortOrder = 'relevance' | 'match' | 'newest'

export interface JobFacets {
  jobTypes: Record<string, number>
  experience: Record<string, number>
  companies: { id: number | null; name: string; count: number }[]
  industries: Record<string, number>
  posted: Record<string, number>
  verification: Partial<Record<VerifyStatus, number>>
  eligibility: Partial<Record<EligibilityStatus, number>>
  /** Jobs per place (the first part of the location). */
  locations: Record<string, number>
  /** Jobs whose last date to apply is within 3, 7 and 14 days. */
  closing: Record<string, number>
}

export interface JobSearchRequest {
  /** Answer at once and read the sources in the background. */
  background?: boolean
  keywords?: string
  location?: string
  remoteOnly?: boolean
  companyIds?: number[] | null
  includeJobBoards?: boolean
  refresh?: boolean
  limit?: number
  offset?: number
  jobTypes?: string[]
  experience?: string[]
  postedWithinDays?: number | null
  salaryOnly?: boolean
  industries?: string[]
  onlyCompanyIds?: number[]
  minMatch?: number | null
  sort?: SortOrder
  /** Only the jobs that are new since this alert was last viewed. */
  alertId?: number | null
  /** Also search every job site in the directory (not only the chosen companies). */
  allSites?: boolean
  postedFrom?: string | null
  postedTo?: string | null
  verification?: 'all' | 'verified'
  eligibility?: 'eligible' | 'possible' | null
  locations?: string[]
  closingWithinDays?: number | null
  hideNotEligible?: boolean
}

/** One website from the job-sources list (GET /api/jobs/sites). */
export interface JobSite {
  name: string
  domain: string
  url: string
  category: string
  bestFor: string
  reliability: string
  /** auto: read by Job Radar; link: opened on the site itself. */
  mode: 'auto' | 'link'
  companyIds?: number[]
  status?: 'ok' | 'error' | 'new'
  statusMessage?: string | null
  jobCount?: number
  lastFetchedAt?: string | null
  /** For link sites: {q} = keywords, {l} = location. */
  searchUrl?: string
  reason?: string
}

export interface JobSitesResponse {
  sites: JobSite[]
  auto: number
  links: number
}

/** A saved search: new jobs matching it are counted (GET /api/alerts). */
export interface JobAlert {
  id: number
  name: string
  search: JobSearchRequest
  newCount: number
  createdAt: string
  lastViewedAt: string
  lastCheckedAt: string | null
}

export interface JobSearchResponse {
  jobs: JobSummary[]
  total: number
  sources: SourceStatus[]
  jobBoards: boolean
  facets: JobFacets
  profileReady: boolean
  /** Jobs still being checked against their official advertisement. */
  checking: { pending: number; queued: number }
  /** Sources still being read in the background (the list grows as each one answers). */
  reading?: { active: boolean; total: number; done: number; pending: string[] } | null
}

export interface AddCustomCompanyResponse {
  company: Company
  status: SourceStatus | null
}

/** Details asked once after the first sign-in (GET/PUT /api/account). */
export interface AccountDetails {
  fullName: string
  phoneNumber: string
  /** YYYY-MM-DD */
  dateOfBirth: string
  gender: 'Male' | 'Female' | 'Other' | 'PreferNotToSay' | ''
  state: string
  city: string | null
  highestQualification: string
}

export interface AccountStatus {
  /** Whether sign-in is in use on this server. */
  enabled: boolean
  /** False until the user has given their account details; the rest of the app stays closed until then. */
  complete: boolean
  email: string
  /** The name from Google or from the sign-up form, to fill in the name field. */
  suggestedName: string
  account: AccountDetails | null
  options: { states: string[]; genders: string[]; qualifications: string[] }
}
