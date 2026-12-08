import { CURRENT_LOCATION_STATES, GENDERS, RELOCATE, citiesFor } from '../../data/profileOptions'
import { ageFromDob, choiceText } from '../../utils/manualProfile'
import { Field, Grid, Section, TextInput, type StepProps } from './fields'
import { Select } from './OptionPicker'

export function PersonalStep({ m, update, errors }: StepProps) {
  const p = m.personal
  const set = (patch: Partial<typeof p>) => update((x) => ({ ...x, personal: { ...x.personal, ...patch } }))
  const age = ageFromDob(p.dob)
  const today = new Date().toISOString().slice(0, 10)

  return (
    <Section title="Personal details" description="Used to contact you and to check age limits. Your date of birth decides most age-based eligibility.">
      <Grid>
        <Field label="Full name (as in your 10th certificate)" required error={errors['personal.fullName']}>
          <TextInput value={p.fullName} onChange={(v) => set({ fullName: v })} maxLength={100} autoComplete="name" invalid={!!errors['personal.fullName']} />
        </Field>
        <Field label="Email" required error={errors['personal.email']}>
          <TextInput type="email" value={p.email} onChange={(v) => set({ email: v })} autoComplete="email" invalid={!!errors['personal.email']} />
        </Field>
        <Field label="Mobile number" required error={errors['personal.phone']} hint="10 digits, without +91">
          <div className="flex">
            <span className="inline-flex items-center rounded-l-lg border border-r-0 border-slate-200 bg-slate-50 px-3 text-sm text-slate-500">+91</span>
            <TextInput
              value={p.phone}
              onChange={(v) => set({ phone: v.replace(/\D/g, '').slice(0, 10) })}
              inputMode="numeric"
              autoComplete="tel-national"
              className="rounded-l-none"
              invalid={!!errors['personal.phone']}
            />
          </div>
        </Field>
        <Field
          label="Date of birth"
          required
          error={errors['personal.dob']}
          hint={age !== null && !errors['personal.dob'] ? `Age today: ${age} years` : 'As in your 10th certificate'}
        >
          <TextInput type="date" value={p.dob} max={today} min="1940-01-01" onChange={(v) => set({ dob: v })} invalid={!!errors['personal.dob']} />
        </Field>
        <Field label="Gender" required error={errors['personal.gender']}>
          <Select source={GENDERS} value={p.gender} onChange={(v) => set({ gender: v })} invalid={!!errors['personal.gender']} />
        </Field>
        <Field label="Current state / UT">
          <Select source={CURRENT_LOCATION_STATES} value={p.state} onChange={(v) => set({ state: v, city: null })} />
        </Field>
        <Field label="Current city">
          <Select
            source={citiesFor(choiceText(p.state))}
            value={p.city}
            onChange={(v) => set({ city: v })}
            placeholder={p.state ? 'Select or type your city' : 'Choose a state first, or type your city'}
          />
        </Field>
        <Field label="Willing to relocate?">
          <Select source={RELOCATE} value={p.relocate} onChange={(v) => set({ relocate: v })} allowOther={false} />
        </Field>
      </Grid>
    </Section>
  )
}
