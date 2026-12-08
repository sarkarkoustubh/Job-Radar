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
