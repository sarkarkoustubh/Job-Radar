import {
  ALL_INDIA,
  DEPUTATION,
  JOB_CATEGORIES,
  JOB_TYPE_PREFERENCES,
  MATCH_MODES,
  MIN_PAY_LEVELS,
  PREFERRED_SECTORS,
  PREFERRED_STATES,
  SALARY_BANDS,
} from '../../data/profileOptions'
import { Field, Grid, Section, TextInput, type StepProps } from './fields'
import { MultiSelect, Select } from './OptionPicker'

export function PreferencesStep({ m, update, errors }: StepProps) {
  const p = m.preferences
  const set = (patch: Partial<typeof p>) => update((x) => ({ ...x, preferences: { ...x.preferences, ...patch } }))

  return (
    <div className="space-y-6">
      <Section title="What jobs do you want?" description="All optional. These filter the job list; they never mark you ineligible.">
        <Grid>
          <Field label="Job categories" className="sm:col-span-2" hint="Leave empty to see every kind of job">
            <MultiSelect source={JOB_CATEGORIES} value={p.jobCategories} onChange={(v) => set({ jobCategories: v })} max={10} />
          </Field>
          <Field label="Preferred sectors" className="sm:col-span-2">
            <MultiSelect source={PREFERRED_SECTORS} value={p.sectors} onChange={(v) => set({ sectors: v })} />
          </Field>
          <Field label="Preferred states" className="sm:col-span-2" hint="Choose “All India” for no preference">
            <MultiSelect source={PREFERRED_STATES} value={p.states} onChange={(v) => set({ states: v })} allowOther={false} exclusive={ALL_INDIA} />
          </Field>
          <Field label="Type of appointment" className="sm:col-span-2">
            <MultiSelect source={JOB_TYPE_PREFERENCES} value={p.jobTypes} onChange={(v) => set({ jobTypes: v })} />
          </Field>
          <Field label="Minimum pay level (7th CPC)">
            <Select source={MIN_PAY_LEVELS} value={p.minPayLevel} onChange={(v) => set({ minPayLevel: v })} allowOther={false} />
          </Field>
          <Field label="Expected monthly salary">
            <Select source={SALARY_BANDS} value={p.salaryBand} onChange={(v) => set({ salaryBand: v })} />
          </Field>
          <Field label="Or an exact range (₹ per month)" error={errors['preferences.salary']} className="sm:col-span-2">
            <div className="flex items-center gap-2">
              <TextInput placeholder="Minimum" inputMode="numeric" value={p.salaryMin} onChange={(v) => set({ salaryMin: v.replace(/\D/g, '') })} invalid={!!errors['preferences.salary']} />
              <span className="text-slate-400">to</span>
              <TextInput placeholder="Maximum" inputMode="numeric" value={p.salaryMax} onChange={(v) => set({ salaryMax: v.replace(/\D/g, '') })} invalid={!!errors['preferences.salary']} />
            </div>
          </Field>
          <Field label="Open to deputation posts?">
            <Select source={DEPUTATION} value={p.deputation} onChange={(v) => set({ deputation: v })} allowOther={false} />
          </Field>
        </Grid>
      </Section>

      <Section title="How should eligibility be checked?">
        <div className="grid gap-3 sm:grid-cols-3">
          {MATCH_MODES.map((mode) => (
            <label
              key={mode.value}
              className={`cursor-pointer rounded-lg border p-3 text-sm transition-colors ${p.matchMode === mode.value ? 'border-indigo-500 bg-indigo-50' : 'border-slate-200 hover:border-slate-300'}`}
            >
              <input type="radio" name="matchMode" className="sr-only" checked={p.matchMode === mode.value} onChange={() => set({ matchMode: mode.value })} />
              <span className="font-medium text-slate-900">{mode.label}</span>
              <span className="mt-1 block text-xs text-slate-500">{mode.hint}</span>
            </label>
          ))}
        </div>
      </Section>
    </div>
  )
}
