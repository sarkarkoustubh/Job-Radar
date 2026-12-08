import type { JobFacets, SortOrder } from '../../types/api'

export interface JobFilters {
  remoteOnly: boolean
  includeJobBoards: boolean
  jobTypes: string[]
  experience: string[]
  postedWithinDays: number | null
  salaryOnly: boolean
  industries: string[]
  onlyCompanyIds: number[]
  minMatch: number | null
  sort: SortOrder
  /** Search every job site, not only the chosen companies. */
  allSites: boolean
  /** verified: only jobs confirmed on the organisation's own website. */
  verification: 'all' | 'verified'
  eligibility: 'eligible' | 'possible' | null
  postedFrom: string | null
  postedTo: string | null
}

export const DEFAULT_FILTERS: JobFilters = {
  remoteOnly: false,
  includeJobBoards: true,
  jobTypes: [],
  experience: [],
  postedWithinDays: null,
  salaryOnly: false,
  industries: [],
  onlyCompanyIds: [],
  minMatch: null,
  sort: 'relevance',
  allSites: true,
  verification: 'verified',
  eligibility: null,
  postedFrom: null,
  postedTo: null,
}

export function activeFilterCount(f: JobFilters): number {
  return (
    (f.eligibility ? 1 : 0) +
    (f.postedFrom || f.postedTo ? 1 : 0) +
    f.jobTypes.length +
    f.experience.length +
    f.industries.length +
    f.onlyCompanyIds.length +
    (f.postedWithinDays ? 1 : 0) +
    (f.salaryOnly ? 1 : 0) +
    (f.remoteOnly ? 1 : 0) +
    (f.minMatch ? 1 : 0)
  )
}

const JOB_TYPE_LABELS: Record<string, string> = {
  'full-time': 'Full-time',
  'part-time': 'Part-time',
  internship: 'Internship',
  contract: 'Contract',
  unspecified: 'Not stated',
}
const EXPERIENCE_LABELS: Record<string, string> = {
  '0-1': 'Fresher (0-1 yr)',
  '1-3': '1-3 years',
  '3-5': '3-5 years',
  '5-10': '5-10 years',
  '10+': '10+ years',
  unspecified: 'Not stated',
}
const EXPERIENCE_ORDER = ['0-1', '1-3', '3-5', '5-10', '10+', 'unspecified']
const JOB_TYPE_ORDER = ['full-time', 'internship', 'contract', 'part-time', 'unspecified']

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value]
}

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <fieldset className="border-t border-slate-100 pt-4 first:border-t-0 first:pt-0">
      <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</legend>
      <div className="space-y-1.5">{children}</div>
    </fieldset>
  )
}

function Check({
  label,
  count,
  checked,
  onChange,
  type = 'checkbox',
}: {
  label: string
  count?: number
  checked: boolean
  onChange: () => void
  type?: 'checkbox' | 'radio'
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 hover:text-slate-900">
      <input
        type={type}
        checked={checked}
        onChange={onChange}
        className={`h-4 w-4 border-slate-300 text-indigo-600 focus:ring-indigo-500 ${type === 'checkbox' ? 'rounded' : ''}`}
      />
      <span className="flex-1 truncate">{label}</span>
      {count !== undefined && <span className="text-xs tabular-nums text-slate-400">{count}</span>}
    </label>
  )
}

/** Sidebar with the search filters. Counts come from the current search (before these filters). */
export function FilterPanel({
  filters,
  facets,
  profileReady,
  jobBoards,
  onChange,
}: {
  filters: JobFilters
  facets: JobFacets | null
  profileReady: boolean
  jobBoards: boolean
  onChange: (f: JobFilters) => void
}) {
  const set = (patch: Partial<JobFilters>) => onChange({ ...filters, ...patch })
  const jobTypes = JOB_TYPE_ORDER.filter((k) => facets?.jobTypes[k])
  const experience = EXPERIENCE_ORDER.filter((k) => facets?.experience[k])
  const industries = Object.entries(facets?.industries ?? {}).sort((a, b) => b[1] - a[1])
  const companies = facets?.companies ?? []

  const v = facets?.verification ?? {}
  const e = facets?.eligibility ?? {}
  const confirmed = (v.official ?? 0) + (v.verified ?? 0)
  const unconfirmed = (v.pending ?? 0) + (v.not_found ?? 0) + (v.unconfirmed ?? 0) + (v.error ?? 0)

  return (
    <div className="space-y-4">
      <Group title="Official advertisement">
        <Check
          type="radio"
          label="Confirmed on the official website"
          count={confirmed}
          checked={filters.verification === 'verified'}
          onChange={() => set({ verification: 'verified' })}
        />
        <Check
          type="radio"
          label="All jobs, confirmed or not"
          count={confirmed + unconfirmed}
          checked={filters.verification === 'all'}
          onChange={() => set({ verification: 'all' })}
        />
      </Group>

      <Group title="Eligibility (from the advertisement)">
        {(
          [
            [null, 'Any', undefined],
            ['possible', 'Eligible or likely eligible', (e.eligible ?? 0) + (e.check ?? 0)],
            ['eligible', 'Eligible by every stated rule', e.eligible ?? 0],
          ] as const
        ).map(([val, label, count]) => (
          <Check
            key={String(val)}
            type="radio"
            label={label}
            count={count}
            checked={filters.eligibility === val}
            onChange={() => set({ eligibility: val })}
          />
        ))}
        {!profileReady && <p className="text-xs text-slate-500">Fill in your profile to check eligibility.</p>}
      </Group>

      <Group title="Posted between">
        <div className="grid grid-cols-2 gap-2">
          <input
            type="date"
            aria-label="Posted from"
            className="input-field px-2 py-1 text-xs"
            value={filters.postedFrom ?? ''}
            max={filters.postedTo ?? undefined}
            onChange={(ev) => set({ postedFrom: ev.target.value || null, postedWithinDays: null })}
          />
          <input
            type="date"
            aria-label="Posted to"
            className="input-field px-2 py-1 text-xs"
            value={filters.postedTo ?? ''}
            min={filters.postedFrom ?? undefined}
            onChange={(ev) => set({ postedTo: ev.target.value || null, postedWithinDays: null })}
          />
        </div>
      </Group>

      {profileReady && (
        <Group title="Match with your profile">
          {[null, 40, 60, 75].map((v) => (
            <Check
              key={String(v)}
              type="radio"
              label={v === null ? 'Any match' : `${v}% or more`}
              checked={filters.minMatch === v}
              onChange={() => set({ minMatch: v })}
            />
          ))}
        </Group>
      )}

      <Group title="Date posted">
        {[
          [null, 'Any time'],
          [1, 'Last 24 hours'],
          [7, 'Last 7 days'],
          [30, 'Last 30 days'],
        ].map(([v, label]) => (
          <Check
            key={String(v)}
            type="radio"
            label={label as string}
            count={v ? facets?.posted[String(v)] ?? 0 : undefined}
            checked={filters.postedWithinDays === v}
            onChange={() => set({ postedWithinDays: v as number | null, postedFrom: null, postedTo: null })}
          />
        ))}
      </Group>

      {jobTypes.length > 0 && (
        <Group title="Job type">
          {jobTypes.map((k) => (
            <Check
              key={k}
              label={JOB_TYPE_LABELS[k] ?? k}
              count={facets?.jobTypes[k]}
              checked={filters.jobTypes.includes(k)}
              onChange={() => set({ jobTypes: toggle(filters.jobTypes, k) })}
            />
          ))}
        </Group>
      )}

      {experience.length > 0 && (
        <Group title="Experience required">
          {experience.map((k) => (
            <Check
              key={k}
              label={EXPERIENCE_LABELS[k] ?? k}
              count={facets?.experience[k]}
              checked={filters.experience.includes(k)}
              onChange={() => set({ experience: toggle(filters.experience, k) })}
            />
          ))}
        </Group>
      )}

      <Group title="Work setup and pay">
        <Check label="Remote jobs only" checked={filters.remoteOnly} onChange={() => set({ remoteOnly: !filters.remoteOnly })} />
        <Check label="Salary shown" checked={filters.salaryOnly} onChange={() => set({ salaryOnly: !filters.salaryOnly })} />
        <Check
          label="Search all job sites"
          checked={filters.allSites}
          onChange={() => set({ allSites: !filters.allSites })}
        />
        {jobBoards && (
          <Check
            label="Include job boards"
            checked={filters.includeJobBoards}
            onChange={() => set({ includeJobBoards: !filters.includeJobBoards })}
          />
        )}
      </Group>

      {industries.length > 1 && (
        <Group title="Industry">
          {industries.map(([name, n]) => (
            <Check
              key={name}
              label={name}
              count={n}
              checked={filters.industries.includes(name)}
              onChange={() => set({ industries: toggle(filters.industries, name) })}
            />
          ))}
        </Group>
      )}

      {companies.length > 1 && (
        <Group title="Company">
          <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1">
            {companies.map((c) => (
              <Check
                key={c.id ?? 0}
                label={c.name}
                count={c.count}
                checked={filters.onlyCompanyIds.includes(c.id ?? 0)}
                onChange={() => set({ onlyCompanyIds: toggle(filters.onlyCompanyIds, c.id ?? 0) })}
              />
            ))}
          </div>
        </Group>
      )}

      {activeFilterCount(filters) > 0 && (
        <button
          type="button"
          className="text-sm font-medium text-indigo-700 hover:underline"
          onClick={() =>
            onChange({
              ...DEFAULT_FILTERS,
              sort: filters.sort,
              includeJobBoards: filters.includeJobBoards,
              allSites: filters.allSites,
              verification: filters.verification,
            })
          }
        >
          Clear all filters
        </button>
      )}
    </div>
  )
}
