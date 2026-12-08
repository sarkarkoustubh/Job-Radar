import type {
  FormOptions,
  HealthStatus,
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
}
