import {
  CATEGORIES,
  CATEGORY_OBC_CENTRAL,
  CATEGORY_OBC_STATE,
  CERTIFICATE_LISTS,
  EX_SERVICE,
  EX_SERVICE_NONE,
  GOVT_EMPLOYEE_STATUSES,
  MARITAL_STATUSES,
  NATIONALITIES,
  PWD_BENCHMARK,
  PWD_CERTIFICATE,
  PWD_TYPES,
  SPECIAL_CATEGORIES,
  STATES_AND_UTS,
  YES_NO,
  findOption,
} from '../../data/profileOptions'
import { is } from '../../utils/manualProfile'
import { Field, Grid, Section, TextInput, type StepProps } from './fields'
import { MultiSelect, Select } from './OptionPicker'

export function EligibilityStep({ m, update, errors }: StepProps) {
  const el = m.eligibility
  const set = (patch: Partial<typeof el>) => update((x) => ({ ...x, eligibility: { ...x.eligibility, ...patch } }))
  // A certificate matters for every category except General and creamy-layer OBC.
  const categoryKey = findOption(CATEGORIES, el.category?.value)?.key
  const reserved = (categoryKey !== undefined && categoryKey !== 'UR') || is(el.category, CATEGORY_OBC_STATE)
  const isObc = is(el.category, CATEGORY_OBC_CENTRAL) || is(el.category, CATEGORY_OBC_STATE)
  const hasPwd = el.pwdCertificate && !is(el.pwdCertificate, 'No')
  const exServ = el.exService && !is(el.exService, EX_SERVICE_NONE)
  const today = new Date().toISOString().slice(0, 10)

  return (
    <div className="space-y-6">
      <Section title="Category" description="Decides age relaxation and reserved vacancies. Choose what your caste certificate says.">
        <Grid>
          <Field label="Category" required error={errors['eligibility.category']}>
            <Select source={CATEGORIES} value={el.category} onChange={(v) => set({ category: v })} allowOther={false} invalid={!!errors['eligibility.category']} />
          </Field>
          {reserved && (
            <Field label="Certificate issued under">
              <Select source={CERTIFICATE_LISTS} value={el.certificateList} onChange={(v) => set({ certificateList: v })} allowOther={false} />
            </Field>
          )}
          {(isObc || is(el.certificateList, 'State list')) && (
            <Field label="Certificate issuing state">
              <Select source={STATES_AND_UTS} value={el.certificateState} onChange={(v) => set({ certificateState: v })} allowOther={false} />
            </Field>
          )}
        </Grid>
      </Section>

      <Section title="Person with Benchmark Disability (PwBD)" description="Under the RPwD Act 2016, reservation and age relaxation need a certificate of 40% or more.">
        <Grid>
          <Field label="Disability certificate">
            <Select
              source={PWD_CERTIFICATE}
              value={el.pwdCertificate}
              onChange={(v) => set({ pwdCertificate: v, ...(is(v, 'No') || !v ? { pwdTypes: [], pwdPercent: '', needsScribe: null } : {}) })}
              allowOther={false}
              clearable={false}
            />
          </Field>
          {hasPwd && (
            <>
              <Field label="Percentage of disability" error={errors['eligibility.pwdPercent']}>
                <TextInput value={el.pwdPercent} onChange={(v) => set({ pwdPercent: v.replace(/[^\d.]/g, '') })} inputMode="decimal" invalid={!!errors['eligibility.pwdPercent']} />
              </Field>
              <Field label="Type of disability" required={is(el.pwdCertificate, PWD_BENCHMARK)} error={errors['eligibility.pwdTypes']} className="sm:col-span-2">
                <MultiSelect source={PWD_TYPES} value={el.pwdTypes} onChange={(v) => set({ pwdTypes: v })} invalid={!!errors['eligibility.pwdTypes']} />
              </Field>
              <Field label="Need a scribe in exams?">
                <Select source={YES_NO} value={el.needsScribe} onChange={(v) => set({ needsScribe: v })} allowOther={false} />
              </Field>
            </>
          )}
        </Grid>
      </Section>

      <Section title="Other eligibility details">
        <Grid>
          <Field label="Nationality" required error={errors['eligibility.nationality']}>
            <Select source={NATIONALITIES} value={el.nationality} onChange={(v) => set({ nationality: v })} invalid={!!errors['eligibility.nationality']} />
          </Field>
          <Field label="Domicile state" hint="Matters for state government jobs">
            <Select source={STATES_AND_UTS} value={el.domicile} onChange={(v) => set({ domicile: v })} allowOther={false} />
          </Field>
          <Field label="Ex-Serviceman status">
            <Select
              source={EX_SERVICE}
              value={el.exService}
              onChange={(v) => set({ exService: v, ...(!v || is(v, EX_SERVICE_NONE) ? { serviceFrom: '', serviceTo: '', rankAtRelease: '' } : {}) })}
              clearable={false}
            />
          </Field>
          <Field label="Marital status" hint="Some posts and age relaxations depend on it">
            <Select source={MARITAL_STATUSES} value={el.maritalStatus} onChange={(v) => set({ maritalStatus: v })} allowOther={false} />
          </Field>
          {exServ && (
            <>
              <Field label="Date of enrolment">
                <TextInput type="date" value={el.serviceFrom} max={today} onChange={(v) => set({ serviceFrom: v })} />
              </Field>
              <Field label="Date of release (or expected)" error={errors['eligibility.serviceTo']}>
                <TextInput type="date" value={el.serviceTo} min={el.serviceFrom || undefined} onChange={(v) => set({ serviceTo: v })} invalid={!!errors['eligibility.serviceTo']} />
              </Field>
              <Field label="Rank at release">
                <TextInput value={el.rankAtRelease} onChange={(v) => set({ rankAtRelease: v })} maxLength={60} />
              </Field>
            </>
          )}
          <Field label="Government employee?" hint="Departmental candidates get age relaxation in many posts">
            <Select source={GOVT_EMPLOYEE_STATUSES} value={el.govtEmployee} onChange={(v) => set({ govtEmployee: v })} />
          </Field>
          <Field label="Special categories" className="sm:col-span-2">
            <MultiSelect source={SPECIAL_CATEGORIES} value={el.specialCategories} onChange={(v) => set({ specialCategories: v })} />
          </Field>
        </Grid>
      </Section>
    </div>
  )
}
