import {
  EMPLOYMENT_TYPES,
  EXPERIENCE_STATUSES,
  EXPERIENCE_STATUS_EXPERIENCED,
  GOVERNMENT_SECTORS,
  GOVT_GROUPS,
  GOVT_ORG_TYPES,
  JOB_TITLES,
  ORGANISATIONS,
  PAY_LEVELS,
  POST_HELD_ON,
  SECTORS,
} from '../../data/profileOptions'
import type { ExperienceEntry } from '../../types/manualProfile'
import { choiceText, emptyExperience, entryDurationYears, is, totalExperienceYears } from '../../utils/manualProfile'
import { AddButton, Checkbox, EntryCard, ErrorBanner, Field, Grid, Section, TextInput, patchItem, type StepProps } from './fields'
import { Select } from './OptionPicker'

const MAX_ENTRIES = 15

export function ExperienceStep({ m, update, errors }: StepProps) {
  const setList = (experience: ExperienceEntry[]) => update((x) => ({ ...x, experience }))
  const patch = (id: string, p: Partial<ExperienceEntry>) => update((x) => ({ ...x, experience: patchItem(x.experience, id, p) }))
  const thisMonth = new Date().toISOString().slice(0, 7)
  const total = totalExperienceYears(m.experience)
  const experienced = is(m.experienceStatus, EXPERIENCE_STATUS_EXPERIENCED)

  return (
    <Section
      title="Work experience"
      description="Many posts ask for a minimum number of years. Overlapping jobs are counted once."
      action={m.experience.length > 0 ? <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">Total: {total} years</span> : undefined}
    >
      <Field label="Experience status" required error={errors['experienceStatus']} className="max-w-md">
        <Select
          source={EXPERIENCE_STATUSES}
          value={m.experienceStatus}
          onChange={(v) =>
            update((x) => ({
              ...x,
              experienceStatus: v,
              experience: is(v, EXPERIENCE_STATUS_EXPERIENCED) && x.experience.length === 0 ? [emptyExperience()] : x.experience,
            }))
          }
          invalid={!!errors['experienceStatus']}
        />
      </Field>
      <ErrorBanner message={errors['experience']} />

      {m.experience.map((e, i) => {
        const k = `experience.${i}`
        const govt = GOVERNMENT_SECTORS.has(choiceText(e.sector))
        const years = entryDurationYears(e)
        const setGovt = (p: Partial<ExperienceEntry['govt']>) => patch(e.id, { govt: { ...e.govt, ...p } })
        return (
          <EntryCard
            key={e.id}
            title={`Job ${i + 1}${e.title ? `: ${choiceText(e.title)}` : ''}${years !== null ? ` (${years} yrs)` : ''}`}
            onRemove={() => setList(m.experience.filter((x) => x.id !== e.id))}
          >
            <Grid>
              <Field label="Job title / designation" required error={errors[`${k}.title`]}>
                <Select source={JOB_TITLES} value={e.title} onChange={(v) => patch(e.id, { title: v })} invalid={!!errors[`${k}.title`]} />
              </Field>
              <Field label="Organisation" required error={errors[`${k}.organisation`]}>
                <Select source={ORGANISATIONS} value={e.organisation} onChange={(v) => patch(e.id, { organisation: v })} invalid={!!errors[`${k}.organisation`]} />
              </Field>
              <Field label="Sector">
                <Select source={SECTORS} value={e.sector} onChange={(v) => patch(e.id, { sector: v })} />
              </Field>
              <Field label="Employment type">
                <Select source={EMPLOYMENT_TYPES} value={e.employmentType} onChange={(v) => patch(e.id, { employmentType: v })} />
              </Field>
              <Field label="Start month" required error={errors[`${k}.start`]}>
                <TextInput type="month" value={e.start} max={thisMonth} onChange={(v) => patch(e.id, { start: v })} invalid={!!errors[`${k}.start`]} />
              </Field>
              <Field label="End month" required={!e.current} error={errors[`${k}.end`]}>
                <TextInput
                  type="month"
                  value={e.current ? '' : e.end}
                  max={thisMonth}
                  min={e.start || undefined}
                  disabled={e.current}
                  onChange={(v) => patch(e.id, { end: v })}
                  invalid={!!errors[`${k}.end`]}
                />
                <div className="mt-2">
                  <Checkbox checked={e.current} onChange={(c) => patch(e.id, { current: c, end: c ? '' : e.end })} label="I currently work here" />
                </div>
              </Field>
              <Field label="Main responsibilities" className="sm:col-span-2" hint={`${e.responsibilities.length}/500`}>
                <textarea
                  className="input-field min-h-[72px]"
                  maxLength={500}
                  value={e.responsibilities}
                  onChange={(ev) => patch(e.id, { responsibilities: ev.target.value })}
                />
              </Field>
            </Grid>
            {govt && (
              <div className="rounded-lg border border-indigo-100 bg-indigo-50/40 p-3 space-y-3">
                <p className="text-xs font-medium text-indigo-800">Government service details (needed for deputation and promotion posts)</p>
                <Grid>
                  <Field label="Type of organisation">
                    <Select source={GOVT_ORG_TYPES} value={e.govt.orgType} onChange={(v) => setGovt({ orgType: v })} />
                  </Field>
                  <Field label="Pay level (7th CPC)">
                    <Select source={PAY_LEVELS} value={e.govt.payLevel} onChange={(v) => setGovt({ payLevel: v })} />
                  </Field>
                  <Field label="Group">
                    <Select source={GOVT_GROUPS} value={e.govt.group} onChange={(v) => setGovt({ group: v })} allowOther={false} />
                  </Field>
                  <Field label="Post held on">
                    <Select source={POST_HELD_ON} value={e.govt.heldOn} onChange={(v) => setGovt({ heldOn: v })} />
                  </Field>
                </Grid>
              </div>
            )}
          </EntryCard>
        )
      })}

      {(experienced || m.experience.length > 0 || (m.experienceStatus && !experienced)) && (
        <AddButton
          label={m.experience.length ? 'Add another job' : 'Add a job, internship or project position'}
          disabled={m.experience.length >= MAX_ENTRIES}
          onClick={() => setList([...m.experience, emptyExperience()])}
        />
      )}
    </Section>
  )
}
