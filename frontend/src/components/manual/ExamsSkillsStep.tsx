import {
  CERTIFICATIONS,
  DEFAULT_EXAM_RESULTS,
  EXAMS,
  EXAM_RESULTS,
  EXAM_SET,
  EXAM_STATE_TET,
  LANGUAGES,
  LANGUAGE_LEVELS,
  SHORTHAND,
  SKILLS,
  STATES_AND_UTS,
  STUDIED_UP_TO,
  TYPING_ENGLISH,
  TYPING_HINDI,
  YES_NO,
  examSubjectsFor,
} from '../../data/profileOptions'
import type { CertificationEntry, ExamEntry, LanguageEntry } from '../../types/manualProfile'
import { choiceText, emptyExam, newId } from '../../utils/manualProfile'
import { AddButton, Checkbox, EntryCard, Field, Grid, Section, TextInput, patchItem, yearOptions, type StepProps } from './fields'
import { MultiSelect, Select } from './OptionPicker'

export function ExamsSkillsStep({ m, update, errors }: StepProps) {
  const patchExam = (id: string, p: Partial<ExamEntry>) => update((x) => ({ ...x, exams: patchItem(x.exams, id, p) }))
  const patchLang = (id: string, p: Partial<LanguageEntry>) => update((x) => ({ ...x, languages: patchItem(x.languages, id, p) }))
  const patchCert = (id: string, p: Partial<CertificationEntry>) => update((x) => ({ ...x, certifications: patchItem(x.certifications, id, p) }))
  const setTyping = (p: Partial<typeof m.typing>) => update((x) => ({ ...x, typing: { ...x.typing, ...p } }))
  const t = m.typing

  return (
    <div className="space-y-6">
      <Section title="Qualifying exams" description="NET, SET, GATE, TET and similar. Teaching and research posts often require one of these.">
        {m.exams.length === 0 && <p className="text-sm text-slate-500">No exams added. Skip this if you have not qualified any.</p>}
        {m.exams.map((x, i) => {
          const k = `exams.${i}`
          const exam = choiceText(x.exam)
          const subjects = examSubjectsFor(exam)
          return (
            <EntryCard key={x.id} title={`Exam ${i + 1}${exam ? `: ${exam}` : ''}`} onRemove={() => update((s) => ({ ...s, exams: s.exams.filter((e) => e.id !== x.id) }))}>
              <Grid>
                <Field label="Exam" required error={errors[`${k}.exam`]}>
                  <Select source={EXAMS} value={x.exam} onChange={(v) => patchExam(x.id, { exam: v, result: null, subject: null, state: null })} invalid={!!errors[`${k}.exam`]} />
                </Field>
                <Field label="Result" required error={errors[`${k}.result`]}>
                  <Select
                    source={EXAM_RESULTS[exam] ?? DEFAULT_EXAM_RESULTS}
                    value={x.result}
                    onChange={(v) => patchExam(x.id, { result: v })}
                    allowOther={false}
                    disabled={!x.exam}
                    invalid={!!errors[`${k}.result`]}
                  />
                </Field>
                <Field label="Subject / paper">
                  {subjects ? (
                    <Select source={subjects} value={x.subject} onChange={(v) => patchExam(x.id, { subject: v })} />
                  ) : (
                    <TextInput value={choiceText(x.subject)} onChange={(v) => patchExam(x.id, { subject: v ? { value: v } : null })} maxLength={100} />
                  )}
                </Field>
                {(exam === EXAM_SET || exam === EXAM_STATE_TET) && (
                  <Field label="State">
                    <Select source={STATES_AND_UTS} value={x.state} onChange={(v) => patchExam(x.id, { state: v })} allowOther={false} />
                  </Field>
                )}
                <Field label="Year qualified" error={errors[`${k}.year`]}>
                  <Select source={yearOptions()} value={x.year ? { value: x.year } : null} onChange={(v) => patchExam(x.id, { year: v?.value ?? '' })} allowOther={false} />
                </Field>
                <Field label="Score / rank / percentile">
                  <TextInput value={x.score} onChange={(v) => patchExam(x.id, { score: v })} maxLength={40} />
                </Field>
                <Field label="Valid until" hint="GATE scores are valid for 3 years">
                  <TextInput type="date" value={x.validUntil} onChange={(v) => patchExam(x.id, { validUntil: v })} />
                </Field>
              </Grid>
            </EntryCard>
          )
        })}
        <AddButton label="Add an exam" disabled={m.exams.length >= 15} onClick={() => update((s) => ({ ...s, exams: [...s.exams, emptyExam()] }))} />
      </Section>

      <Section title="Languages" description="Many state jobs need the local language studied up to 10th.">
        {m.languages.map((l, i) => (
          <EntryCard key={l.id} title={`Language ${i + 1}${l.language ? `: ${choiceText(l.language)}` : ''}`} onRemove={() => update((s) => ({ ...s, languages: s.languages.filter((e) => e.id !== l.id) }))}>
            <Grid>
              <Field label="Language" required error={errors[`languages.${i}.language`]}>
                <Select source={LANGUAGES} value={l.language} onChange={(v) => patchLang(l.id, { language: v })} invalid={!!errors[`languages.${i}.language`]} />
              </Field>
              <Field label="Proficiency">
                <Select source={LANGUAGE_LEVELS} value={l.level} onChange={(v) => patchLang(l.id, { level: v })} allowOther={false} />
              </Field>
              <Field label="Can you">
                <div className="flex gap-4 pt-2">
                  <Checkbox checked={l.read} onChange={(c) => patchLang(l.id, { read: c })} label="Read" />
                  <Checkbox checked={l.write} onChange={(c) => patchLang(l.id, { write: c })} label="Write" />
                  <Checkbox checked={l.speak} onChange={(c) => patchLang(l.id, { speak: c })} label="Speak" />
                </div>
              </Field>
              <Field label="Studied as a subject up to">
                <Select source={STUDIED_UP_TO} value={l.studiedUpTo} onChange={(v) => patchLang(l.id, { studiedUpTo: v })} allowOther={false} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add a language"
          disabled={m.languages.length >= 12}
          onClick={() =>
            update((s) => ({ ...s, languages: [...s.languages, { id: newId(), language: null, read: true, write: true, speak: true, level: null, studiedUpTo: null }] }))
          }
        />
      </Section>

      <Section title="Typing and stenography" description="Needed for clerical, data-entry and stenographer posts.">
        <Grid>
          <Field label="English typing speed">
            <Select source={TYPING_ENGLISH} value={t.english} onChange={(v) => setTyping({ english: v })} allowOther={false} />
          </Field>
          <Field label="Hindi typing speed">
            <Select source={TYPING_HINDI} value={t.hindi} onChange={(v) => setTyping({ hindi: v })} allowOther={false} />
          </Field>
          <Field label="English shorthand">
            <Select source={SHORTHAND} value={t.shorthandEnglish} onChange={(v) => setTyping({ shorthandEnglish: v })} allowOther={false} />
          </Field>
          <Field label="Hindi shorthand">
            <Select source={SHORTHAND} value={t.shorthandHindi} onChange={(v) => setTyping({ shorthandHindi: v })} allowOther={false} />
          </Field>
          <Field label="Typing in another language" hint="E.g. “Bengali, 30 wpm”">
            <TextInput value={t.other} onChange={(v) => setTyping({ other: v })} maxLength={80} />
          </Field>
          <Field label="Have a typing / steno certificate?">
            <Select source={YES_NO} value={t.hasCertificate} onChange={(v) => setTyping({ hasCertificate: v })} allowOther={false} />
          </Field>
        </Grid>
      </Section>

      <Section title="Certifications" description="Computer courses (CCC, O Level), professional and language certificates.">
        {m.certifications.map((c, i) => (
          <EntryCard key={c.id} title={`Certification ${i + 1}`} onRemove={() => update((s) => ({ ...s, certifications: s.certifications.filter((e) => e.id !== c.id) }))}>
            <Grid>
              <Field label="Certification" required error={errors[`certifications.${i}.name`]}>
                <Select source={CERTIFICATIONS} value={c.name} onChange={(v) => patchCert(c.id, { name: v })} invalid={!!errors[`certifications.${i}.name`]} />
              </Field>
              <Field label="Issued by">
                <TextInput value={c.issuer} onChange={(v) => patchCert(c.id, { issuer: v })} maxLength={100} />
              </Field>
              <Field label="Year">
                <Select source={yearOptions()} value={c.year ? { value: c.year } : null} onChange={(v) => patchCert(c.id, { year: v?.value ?? '' })} allowOther={false} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add a certification"
          disabled={m.certifications.length >= 20}
          onClick={() => update((s) => ({ ...s, certifications: [...s.certifications, { id: newId(), name: null, issuer: '', year: '' }] }))}
        />
      </Section>

      <Section title="Skills" description="Up to 30. Used for keyword matching against job ads.">
        <MultiSelect source={SKILLS} value={m.skills} onChange={(v) => update((s) => ({ ...s, skills: v }))} max={30} placeholder="Search skills, e.g. Python, Tally, lab techniques" />
      </Section>
    </div>
  )
}
