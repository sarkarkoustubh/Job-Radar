import type {
  AppSettings,
  HealthStatus,
  JobDetail,
  JobsResponse,
  JobsTab,
  MatchMode,
  Profile,
  ProfileWhatIWant,
  ProfileWhoIAm,
  RunDetailResponse,
  RunSummary,
  SourceItem,
  SourceTestConfig,
  SourceTestResult,
  TrackerInfo,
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
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body?.detail === 'string') {
        detail = body.detail
      } else if (body?.detail) {
        detail = JSON.stringify(body.detail)
      }
    } catch {
      const text = await res.text().catch(() => '')
      if (text) detail = text
    }
    throw new ApiError(res.status, detail)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return (await res.json()) as T
}

function buildQuery(params: Record<string, string | number | boolean | null | undefined | string[]>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue
    if (Array.isArray(v)) {
      if (v.length === 0) continue
      sp.set(k, v.join(','))
    } else {
      sp.set(k, String(v))
    }
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  getHealth(): Promise<HealthStatus> {
    return request<HealthStatus>('/health')
  },

  // Jobs
  getJobs(params: {
    tab?: JobsTab
    profile_id?: number | null
    mode?: MatchMode
    q?: string
    source_id?: number | null
    degrees?: string[]
    subjects?: string[]
    marks_percent?: number | null
    exams?: string[]
    has_phd?: boolean
    experience_years?: number | null
    age_years?: number | null
    category?: string
    job_types?: string[]
    keywords?: string[]
  }): Promise<JobsResponse> {
    const qs = buildQuery({
      tab: params.tab,
      profile_id: params.profile_id,
      mode: params.mode,
      q: params.q,
      source_id: params.source_id,
      degrees: params.degrees,
      subjects: params.subjects,
      marks_percent: params.marks_percent,
      exams: params.exams,
      has_phd: params.has_phd,
      experience_years: params.experience_years,
      age_years: params.age_years,
      category: params.category,
      job_types: params.job_types,
      keywords: params.keywords,
    })
    return request<JobsResponse>(`/jobs${qs}`)
  },

  getJobDetail(postId: number | string, params?: { profile_id?: number | null; mode?: MatchMode }): Promise<JobDetail> {
    const qs = buildQuery({
      profile_id: params?.profile_id,
      mode: params?.mode,
    })
    return request<JobDetail>(`/jobs/${postId}${qs}`)
  },

  evaluatePreview(payload: {
    profile_id?: number | null
    mode: MatchMode
    who_i_am: Partial<ProfileWhoIAm>
    what_i_want: Partial<ProfileWhatIWant>
    tab?: JobsTab
    q?: string
    source_id?: number | null
  }): Promise<JobsResponse> {
    return request<JobsResponse>('/jobs/evaluate-preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  updateTracker(postId: number, payload: { status: string; notes: string }): Promise<TrackerInfo> {
    return request<TrackerInfo>(`/tracker/${postId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },

  // Profiles
  getProfiles(): Promise<Profile[]> {
    return request<Profile[]>('/profiles')
  },

  createProfile(payload: {
    name: string
    mode: MatchMode
    who_i_am: ProfileWhoIAm
    what_i_want: ProfileWhatIWant
  }): Promise<Profile> {
    return request<Profile>('/profiles', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  updateProfile(
    id: number,
    payload: Partial<{
      name: string
      mode: MatchMode
      who_i_am: ProfileWhoIAm
      what_i_want: ProfileWhatIWant
    }>
  ): Promise<Profile> {
    return request<Profile>(`/profiles/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },

  uploadCv(file: File, options?: { profile_id?: number; name?: string }): Promise<{
    profile?: Profile
    who_i_am?: ProfileWhoIAm
    filename?: string
    cv_filename?: string
  }> {
    const form = new FormData()
    form.append('file', file)
    if (options?.profile_id) form.append('profile_id', String(options.profile_id))
    if (options?.name) form.append('name', options.name)
    return request('/profiles/upload-cv', {
      method: 'POST',
      body: form,
    })
  },

  // Sources / Websites
  getSources(): Promise<SourceItem[]> {
    return request<SourceItem[]>('/sources')
  },

  createSource(payload: {
    name: string
    key?: string
    base_url: string
    source_type?: string
    enabled?: boolean
    config: Record<string, unknown>
  }): Promise<SourceItem> {
    return request<SourceItem>('/sources', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  updateSource(
    id: number,
    payload: Partial<{
      name: string
      enabled: boolean
      base_url: string
      config: Record<string, unknown>
    }>
  ): Promise<SourceItem> {
    return request<SourceItem>(`/sources/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },

  testSource(config: SourceTestConfig): Promise<SourceTestResult> {
    return request<SourceTestResult>('/sources/test', {
      method: 'POST',
      body: JSON.stringify(config),
    })
  },

  // Runs & Coverage
  getRuns(): Promise<RunSummary[]> {
    return request<RunSummary[]>('/runs')
  },

  getRunDetail(runId: number | string): Promise<RunDetailResponse> {
    return request<RunDetailResponse>(`/runs/${runId}`)
  },

  startRun(payload: {
    date_from: string
    date_to: string
    source_ids: number[]
    profile_id?: number | null
  }): Promise<RunSummary> {
    return request<RunSummary>('/runs', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  uploadRunPdf(payload: {
    file: File
    date_from: string
    date_to: string
    profile_id?: number | null
  }): Promise<RunSummary> {
    const form = new FormData()
    form.append('file', payload.file)
    form.append('date_from', payload.date_from)
    form.append('date_to', payload.date_to)
    if (payload.profile_id) form.append('profile_id', String(payload.profile_id))
    return request<RunSummary>('/runs/upload-pdf', {
      method: 'POST',
      body: form,
    })
  },

  retryFailedAds(runId: number): Promise<RunSummary> {
    return request<RunSummary>(`/runs/${runId}/retry-failed`, {
      method: 'POST',
    })
  },

  // Settings
  getSettings(): Promise<AppSettings> {
    return request<AppSettings>('/settings')
  },

  updateSettings(payload: Partial<AppSettings>): Promise<AppSettings> {
    return request<AppSettings>('/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },
}
