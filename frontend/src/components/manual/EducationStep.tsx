import {
  BOARDS,
  DEGREES_BY_LEVEL,
  DIVISIONS,
  INSTITUTES,
  INSTITUTE_CATEGORIES,
  LEVEL_10TH,
  LEVEL_12TH,
  MARKS_SCALES,
  QUALIFICATION_LEVELS,
  RESULT_COMPLETED,
  RESULT_STATUSES,
  SCALE_DIVISION,
  SCALE_PERCENT,
  SPECIALISATIONS,
  STUDY_MODES,
  findOption,
  streamGroupsFor,
} from '../../data/profileOptions'
import type { EducationEntry } from '../../types/manualProfile'
import { choiceText, emptyEducation, is, marksPercent } from '../../utils/manualProfile'
import { AddButton, EntryCard, ErrorBanner, Field, Grid, Section, TextInput, patchItem, yearOptions, type StepProps } from './fields'
import { MultiSelect, Select } from './OptionPicker'

const MAX_ENTRIES = 12

export function EducationStep({ m, update, errors }: StepProps) {
  const setList = (education: EducationEntry[]) => update((x) => ({ ...x, education }))
  const patch = (id: string, p: Partial<EducationEntry>) => update((x) => ({ ...x, education: patchItem(x.education, id, p) }))

  return (
    <Section
      title="Education"
      description="Add every qualification you hold or are pursuing, starting with 10th. Eligibility uses completed qualifications only."
    >
      <ErrorBanner message={errors['education']} />
      {m.education.map((e, i) => {
        const k = `education.${i}`
        const level = choiceText(e.level)
        const isSchool = is(e.level, LEVEL_10TH) || is(e.level, LEVEL_12TH)
        const degreeSource = DEGREES_BY_LEVEL[level] ?? []
        const scaleKey = findOption(MARKS_SCALES, e.marksScale?.value)?.key
        const pct = marksPercent(e)
        const ongoing = e.resultStatus && !is(e.resultStatus, RESULT_COMPLETED)
        return (
          <EntryCard
            key={e.id}
            title={`Qualification ${i + 1}${e.degree ? `: ${choiceText(e.degree)}` : ''}`}
            onRemove={m.education.length > 1 ? () => setList(m.education.filter((x) => x.id !== e.id)) : undefined}
          >
            <Grid>
              <Field label="Qualification level" required error={errors[`${k}.level`]}>
                <Select
                  source={QUALIFICATION_LEVELS}
                  value={e.level}
                  onChange={(v) => patch(e.id, { level: v, degree: null, streams: [], board: null, institute: null })}
                  invalid={!!errors[`${k}.level`]}
                />
              </Field>
              <Field label="Degree / qualification" required error={errors[`${k}.degree`]}>
                <Select
                  source={degreeSource}
                  value={e.degree}
                  onChange={(v) => patch(e.id, { degree: v })}
                  placeholder={level ? 'Select or type your degree' : 'Choose the level first'}
                  disabled={!e.level}
                  invalid={!!errors[`${k}.degree`]}
                />
              </Field>
              {!is(e.level, LEVEL_10TH) && (
                <Field
                  label={isSchool ? 'Stream / subjects' : 'Subject / branch / discipline'}
                  required
                  error={errors[`${k}.streams`]}
                  hint="Choose the main subject(s). Search, e.g. “physics” or “cse”."
                  className="sm:col-span-2"
                >
                  <MultiSelect
                    source={streamGroupsFor(level, choiceText(e.degree))}
                    value={e.streams}
                    onChange={(v) => patch(e.id, { streams: v })}
                    max={6}
                    invalid={!!errors[`${k}.streams`]}
                  />
                </Field>
              )}
              {isSchool ? (
                <Field label="Board" required error={errors[`${k}.board`]}>
                  <Select source={BOARDS} value={e.board} onChange={(v) => patch(e.id, { board: v })} invalid={!!errors[`${k}.board`]} />
                </Field>
              ) : (
                <>
                  {e.level && (
                    <Field label="Specialisation">
                      <Select source={SPECIALISATIONS} value={e.specialisation} onChange={(v) => patch(e.id, { specialisation: v })} />
                    </Field>
                  )}
                  <Field label="University / institute" required error={errors[`${k}.institute`]} hint="Not listed? Choose “Other” and type the name.">
                    <Select source={INSTITUTES} value={e.institute} onChange={(v) => patch(e.id, { institute: v })} invalid={!!errors[`${k}.institute`]} />
                  </Field>
                  <Field label="Type of institute">
                    <Select source={INSTITUTE_CATEGORIES} value={e.instituteCategory} onChange={(v) => patch(e.id, { instituteCategory: v })} />
                  </Field>
                  <Field label="Mode of study">
                    <Select source={STUDY_MODES} value={e.mode} onChange={(v) => patch(e.id, { mode: v })} />
                  </Field>
                </>
              )}
              <Field label="Result status" required error={errors[`${k}.resultStatus`]}>
                <Select source={RESULT_STATUSES} value={e.resultStatus} onChange={(v) => patch(e.id, { resultStatus: v })} allowOther={false} invalid={!!errors[`${k}.resultStatus`]} />
              </Field>
              <Field label={ongoing ? 'Expected year of passing' : 'Year of passing'} required error={errors[`${k}.year`]}>
                <Select
                  source={yearOptions(ongoing ? 6 : 0)}
                  value={e.year ? { value: e.year } : null}
                  onChange={(v) => patch(e.id, { year: v?.value ?? '' })}
                  allowOther={false}
                  invalid={!!errors[`${k}.year`]}
                />
              </Field>
              <Field label="Marks scale" hint={ongoing ? 'Enter marks up to the latest semester, if any.' : undefined}>
                <Select
                  source={MARKS_SCALES}
                  value={e.marksScale}
                  onChange={(v) => patch(e.id, { marksScale: v, marks: '', division: null })}
                  allowOther={false}
                />
              </Field>
              {e.marksScale && !is(e.marksScale, SCALE_DIVISION) && (
                <Field
                  label={is(e.marksScale, SCALE_PERCENT) ? 'Percentage' : `CGPA (out of ${scaleKey})`}
                  error={errors[`${k}.marks`]}
                  hint={pct.estimated && pct.value !== null ? `About ${pct.value}% (approximate conversion)` : undefined}
                >
                  <TextInput
                    value={e.marks}
                    onChange={(v) => patch(e.id, { marks: v.replace(/[^\d.]/g, '') })}
                    inputMode="decimal"
                    invalid={!!errors[`${k}.marks`]}
                  />
                </Field>
              )}
              {e.marksScale && (
                <Field label="Division / class">
                  <Select source={DIVISIONS} value={e.division} onChange={(v) => patch(e.id, { division: v })} />
                </Field>
              )}
              {e.marksScale && !is(e.marksScale, SCALE_PERCENT) && !is(e.marksScale, SCALE_DIVISION) && (
                <Field label="University conversion formula" hint="E.g. “(CGPA − 0.5) × 10”, if your university prescribes one.">
                  <TextInput value={e.conversionNote} onChange={(v) => patch(e.id, { conversionNote: v })} maxLength={120} />
                </Field>
              )}
            </Grid>
          </EntryCard>
        )
      })}
      <AddButton label="Add another qualification" disabled={m.education.length >= MAX_ENTRIES} onClick={() => setList([...m.education, emptyEducation()])} />
    </Section>
  )
}
