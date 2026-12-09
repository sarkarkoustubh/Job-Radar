import type {
  AccountDetails,
  AccountStatus,
  AddCustomCompanyResponse,
  Company,
  FormOptions,
  HealthStatus,
  JobDetail,
  JobAlert,
  JobInsights,
  JobSearchRequest,
  JobSearchResponse,
  JobSitesResponse,
  ProfileForm,
  ProfileSummary,
  ResumeParseResult,
} from '../types/api'
import { accessToken, authEnabled, supabase } from '../auth'
import type { FullProfile, MatchMode, ProfileWhatIWant, ProfileWhoIAm } from '../types/manualProfile'

const API_BASE = '/api'

/** Fired when the server says the account details are still missing. */
export const ACCOUNT_INCOMPLETE = 'account-incomplete'

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await accessToken()
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  })
  if (res.status === 401 && authEnabled) {
    await supabase?.auth.signOut() // the sign-in ended: show the sign-in page again
  }
  if (res.status === 403 && res.headers.get('X-Account') === 'incomplete') {
    window.dispatchEvent(new Event(ACCOUNT_INCOMPLETE)) // back to the account step
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body?.detail === 'string') detail = body.detail
      else if (body?.detail) detail = JSON.stringify(body.detail)
    } catch {
      // not JSON
    }
    throw new ApiError(res.status, detail)
  }
  return (await res.json()) as T
}

export const api = {
  health: () => request<HealthStatus>('/health'),

  getAccount: () => request<AccountStatus>('/account'),
  saveAccount: (details: AccountDetails & { acceptedTerms: boolean }) =>
    request<AccountStatus>('/account', { method: 'PUT', body: JSON.stringify(details) }),

  listProfiles: () => request<ProfileSummary[]>('/profiles'),

  formOptions: () => request<FormOptions>('/resume/options'),

  parseResume: (file: File) => {
    const body = new FormData()
    body.append('file', file)
    return request<ResumeParseResult>('/resume/parse', { method: 'POST', body })
  },

  getProfileForm: (profileId: number) => request<ProfileForm | null>(`/resume/profiles/${profileId}/form`),

  saveProfileForm: (profileId: number, form: ProfileForm) =>
    request<ProfileSummary>(`/resume/profiles/${profileId}/form`, {
      method: 'PUT',
      body: JSON.stringify(form),
    }),

  // Job search
  listCompanies: (q = '', limit = 40) =>
    request<Company[]>(`/companies?${new URLSearchParams({ q, limit: String(limit) })}`),

  selectedCompanies: () => request<Company[]>('/companies/selected'),

  addCompanies: (companyIds: number[]) =>
    request<Company[]>('/companies/selected', { method: 'POST', body: JSON.stringify({ companyIds }) }),

  /** Make the user's list exactly these companies and job sites. */
  setCompanies: (companyIds: number[]) =>
    request<Company[]>('/companies/selected', { method: 'PUT', body: JSON.stringify({ companyIds }) }),

  removeCompany: (companyId: number) =>
    request<{ removed: boolean }>(`/companies/selected/${companyId}`, { method: 'DELETE' }),

  addCustomCompany: (url: string, name?: string) =>
    request<AddCustomCompanyResponse>('/companies/custom', {
      method: 'POST',
      body: JSON.stringify({ url, name: name || null }),
    }),

  jobsMeta: () => request<{ jobBoards: boolean; profileReady: boolean }>('/jobs/meta'),

  jobSites: () => request<JobSitesResponse>('/jobs/sites'),

  searchJobs: (payload: JobSearchRequest) =>
    request<JobSearchResponse>('/jobs/search', { method: 'POST', body: JSON.stringify(payload) }),

  getJob: (jobId: number) => request<JobDetail>(`/jobs/${jobId}`),

  getJobInsights: (jobId: number) => request<JobInsights>(`/jobs/${jobId}/insights`),

  listAlerts: () => request<JobAlert[]>('/alerts'),

  alertsSummary: () => request<{ alerts: number; newCount: number }>('/alerts/summary'),

  createAlert: (search: JobSearchRequest, name?: string) =>
    request<JobAlert>('/alerts', { method: 'POST', body: JSON.stringify({ search, name: name || null }) }),

  markAlertSeen: (id: number) => request<JobAlert>(`/alerts/${id}/seen`, { method: 'POST' }),

  deleteAlert: (id: number) => request<{ deleted: number }>(`/alerts/${id}`, { method: 'DELETE' }),
  // Manual entry form (/profile/manual): reads and merges into the full profile.
  getProfile: (profileId: number) => request<FullProfile>(`/profiles/${profileId}`),

  updateProfile: (
    profileId: number,
    payload: Partial<{ name: string; mode: MatchMode; who_i_am: Partial<ProfileWhoIAm>; what_i_want: Partial<ProfileWhatIWant> }>,
  ) =>
    request<FullProfile>(`/profiles/${profileId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
}
