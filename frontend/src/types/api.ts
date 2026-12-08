export type MatchMode = 'cv_only' | 'manual_only' | 'hybrid'
export type Verdict = 'ELIGIBLE' | 'NEEDS_CHECK' | 'NOT_ELIGIBLE'
export type JobsTab = 'eligible' | 'needs_check' | 'all' | 'saved'
export type CriterionStatus = 'pass' | 'fail' | 'check'
export type TrackerStatus = 'none' | 'saved' | 'applied' | 'dismissed'

export type AdState =
  | 'DISCOVERED'
  | 'LISTING_PAGE_READ'
  | 'OFFICIAL_LINK_FOUND'
  | 'OFFICIAL_DOC_DOWNLOADED'
  | 'TEXT_EXTRACTED'
  | 'POSTS_EXTRACTED'
  | 'EVALUATED'
  | 'FAILED'

export interface HealthStatus {
  status: string
  ai_configured: boolean
}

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
}

export interface ProfileWhatIWant {
  job_types: string[]
  preferred_states: string[]
  min_pay_level: number | null
  keywords: string[]
}

export interface Profile {
  id: number
  name: string
  mode: MatchMode
  is_default?: boolean
  cv_filename?: string | null
  who_i_am: ProfileWhoIAm
  what_i_want: ProfileWhatIWant
  created_at?: string
  updated_at?: string
}

export interface JobCounts {
  eligible: number
  needs_check: number
  all: number
  saved: number
  failed_ads: number
}

export interface JobListItem {
  id: number
  advertisement_id: number
  post_title: string
  organization: string
  advt_no: string | null
  pay_level: string | null
  start_date: string | null
  last_date: string | null
  days_left: number | null
  vacancies_total: number | null
  verdict: Verdict
  verdict_summary: string
  official_pdf_url: string | null
  official_page_url: string | null
  apply_url: string | null
  sources_seen: string[]
  tracker_status: TrackerStatus | null
  ad_state: AdState | string
}

export interface JobsResponse {
  items: JobListItem[]
  total: number
  counts: JobCounts
}

export interface RoleOverview {
  summary: string
  day_to_day: string[]
  career_path: string
  is_ai_generated: boolean
}

export interface CriterionCheck {
  criterion: string
  label: string
  status: CriterionStatus
  requirement: string
  candidate_value: string
  evidence_quote: string
}

export interface SightingInfo {
  source_name: string
  source_key?: string
  listing_url: string
  listed_date: string | null
}

export interface StateHistoryEntry {
  state: string
  timestamp?: string
  at?: string
  detail?: string
  evidence?: Record<string, unknown> | string
}

export interface TrackerInfo {
  status: TrackerStatus | string
  notes: string
  updated_at?: string
}

export interface JobDetail extends JobListItem {
  ai_overview: RoleOverview | null
  vacancies_breakdown: Record<string, number | string>
  age_limit: string | null
  fee: string | null
  selection_process: string | null
  location: string | null
  raw_eligibility_text: string
  checklist: CriterionCheck[]
  sightings: SightingInfo[]
  local_pdf_url: string | null
  tracker: TrackerInfo
  state_history: StateHistoryEntry[]
}

export interface SourceItem {
  id: number
  key: string
  name: string
  source_type: string
  category?: string
  base_url: string
  enabled: boolean
  config: Record<string, unknown>
  notes?: string
  tier?: number
  health_status?: string
  health_alert?: string | null
  last_run_at?: string | null
  last_discovered_count?: number | null
}

export interface SourceTestConfig {
  name?: string
  base_url?: string
  listing_url: string
  item_selector: string
  title_selector: string
  link_selector: string
  date_selector?: string
  date_format?: string
  next_page_selector?: string
  page_url_template?: string
}

export interface SourceTestResult {
  ok: boolean
  items_found: number
  sample_items: Array<{
    title: string
    listing_url: string
    listed_date?: string | null
  }>
  error?: string | null
  errors?: string[]
  page_url?: string
}

export interface BoundaryProofInfo {
  reached: boolean
  stop_reason: string
  last_page: number
  oldest_item_date: string | null
  newest_item_date: string | null
  cross_checked_source?: string | null
  page_gaps?: number[]
}

export interface SourceRunInfo {
  id: number
  run_id: number
  source_id: number
  source_key: string
  source_name: string
  status: 'PENDING' | 'RUNNING' | 'COMPLETE' | 'INCOMPLETE' | 'FAILED' | string
  pages_walked: number
  discovered_count: number
  evaluated_count: number
  failed_count: number
  coverage_percent: number
  boundary_proof: BoundaryProofInfo | null
  health_alert?: string | null
  errors?: string[]
}

export interface AdLedgerItem {
  id: number
  title: string
  organization: string | null
  advt_no: string | null
  state: AdState | string
  failure_reason: string | null
  official_pdf_url: string | null
  official_page_url: string | null
  local_pdf_url?: string | null
  doc_sha256?: string | null
  page_count?: number | null
  chars_extracted?: number | null
  ocr_used?: boolean
  sources_seen: string[]
  posts_count: number
  post_ids?: number[]
  state_history?: StateHistoryEntry[]
}

export interface RunSummary {
  id: number
  date_from: string
  date_to: string
  status: 'PENDING' | 'RUNNING' | 'COMPLETE' | 'INCOMPLETE' | 'FAILED' | string
  profile_id?: number | null
  started_at?: string | null
  finished_at?: string | null
  total_discovered?: number
  total_evaluated?: number
  total_failed?: number
  coverage_percent?: number
  source_runs?: SourceRunInfo[]
}

export interface RunDetailResponse {
  run: RunSummary
  source_runs: SourceRunInfo[]
  ads_ledger: AdLedgerItem[]
}

export interface AppSettings {
  gemini_api_key?: string
  gemini_api_key_set?: boolean
  gemini_model?: string
  ai_provider?: string
  pdf_watch_folder: string
  schedule_enabled?: boolean
  schedule_frequency?: 'daily' | 'weekly' | string
  schedule_time?: string
  auto_scan_schedule?: 'off' | 'daily' | 'weekly' | string
  auto_scan_time?: string
  auto_scan_day?: string
  auto_scan_lookback_days?: number
}

export interface ManualFilterOverrides {
  degrees: string[]
  subjects: string[]
  marks_percent: number | null
  exams: string[]
  has_phd: boolean
  experience_years: number | null
  age_years: number | null
  category: string
  is_pwbd: boolean
  job_types: string[]
  preferred_states: string[]
  min_pay_level: number | null
  keywords: string[]
  source_id: number | null
}
