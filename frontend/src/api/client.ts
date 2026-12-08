import type {
  AddCustomCompanyResponse,
  Company,
  FormOptions,
  HealthStatus,
  JobDetail,
  JobAlert,
  JobInsights,
  JobSearchRequest,
  JobSearchResponse,
  ProfileForm,
  ProfileSummary,
  ResumeParseResult,
} from '../types/api'

const API_BASE = '/api'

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
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
  })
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

  removeCompany: (companyId: number) =>
    request<{ removed: boolean }>(`/companies/selected/${companyId}`, { method: 'DELETE' }),

  addCustomCompany: (url: string, name?: string) =>
    request<AddCustomCompanyResponse>('/companies/custom', {
      method: 'POST',
      body: JSON.stringify({ url, name: name || null }),
    }),

  jobsMeta: () => request<{ jobBoards: boolean }>('/jobs/meta'),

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
}
