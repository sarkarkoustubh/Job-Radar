import type { ReactNode } from 'react'
import { AlertTriangle, Pencil } from 'lucide-react'
import { choiceText, derivedSummary, STEPS, totalExperienceYears, warnings } from '../../utils/manualProfile'
import { Field, Section, TextInput, type StepProps } from './fields'

interface ReviewProps extends StepProps {
  profileName: string
  setProfileName: (v: string) => void
  goTo: (step: number) => void
}

const join = (xs: string[]) => xs.filter(Boolean).join(', ') || '—'

function Block({ title, step, goTo, children }: { title: string; step: number; goTo: (s: number) => void; children: ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
        <button type="button" className="btn-ghost py-1 text-xs" onClick={() => goTo(step)}>
          <Pencil className="h-3.5 w-3.5" /> Edit
        </button>
      </div>
      <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[10rem_1fr]">{children}</dl>
    </div>
  )
}

const Row = ({ k, v }: { k: string; v: ReactNode }) => (
  <>
    <dt className="text-slate-500">{k}</dt>
    <dd className="text-slate-900">{v}</dd>
  </>
)

export function ReviewStep({ m, errors, profileName, setProfileName, goTo }: ReviewProps) {
  const d = derivedSummary(m)
  const warn = warnings(m)
  const p = m.personal
  const el = m.eligibility

  return (
    <div className="space-y-6">
      <Section title="Save your profile" description="Check your details. Use Edit to change any section.">
        <Field label="Profile name" required error={errors['profileName']} hint="E.g. “My profile” or “Assistant Professor jobs”" className="max-w-md">
          <TextInput value={profileName} onChange={setProfileName} maxLength={80} invalid={!!errors['profileName']} />
        </Field>

        <div className="rounded-lg border border-indigo-100 bg-indigo-50/50 p-4">
          <h3 className="mb-2 text-sm font-semibold text-indigo-900">What the eligibility check will use</h3>
          <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[10rem_1fr]">
            <Row k="Age" v={d.age !== null ? `${d.age} years` : '—'} />
            <Row k="Highest qualification" v={d.highest} />
            <Row k="Marks" v={d.marks !== null ? `${d.marks}%` : '—'} />
            <Row k="Experience" v={`${d.experience} years`} />
            <Row k="Exams" v={join(d.exams)} />
            <Row k="Category" v={`${d.category}${d.pwbd ? ' · PwBD' : ''}`} />
          </dl>
        </div>

        {warn.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 space-y-1">
            {warn.map((w) => (
              <p key={w} className="flex gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                {w}
              </p>
            ))}
          </div>
        )}
      </Section>

      <div className="grid gap-4 lg:grid-cols-2">
        <Block title={STEPS[0]} step={0} goTo={goTo}>
          <Row k="Name" v={p.fullName || '—'} />
          <Row k="Email" v={p.email || '—'} />
          <Row k="Mobile" v={p.phone ? `+91 ${p.phone}` : '—'} />
          <Row k="Date of birth" v={p.dob || '—'} />
          <Row k="Gender" v={choiceText(p.gender) || '—'} />
          <Row k="Location" v={join([choiceText(p.city), choiceText(p.state)])} />
        </Block>
        <Block title={STEPS[1]} step={1} goTo={goTo}>
          {m.education.map((e) => (
            <Row
              key={e.id}
              k={e.year || '—'}
              v={
                <>
                  {choiceText(e.degree) || choiceText(e.level) || '—'}
                  {e.streams.length > 0 && <span className="text-slate-500"> · {join(e.streams.map(choiceText))}</span>}
                  {e.marks && <span className="text-slate-500"> · {e.marks}</span>}
                  <span className="block text-xs text-slate-500">{join([choiceText(e.institute) || choiceText(e.board), choiceText(e.resultStatus)])}</span>
                </>
              }
            />
          ))}
        </Block>
        <Block title={STEPS[2]} step={2} goTo={goTo}>
          <Row k="Status" v={choiceText(m.experienceStatus) || '—'} />
          {m.experience.map((e) => (
            <Row key={e.id} k={`${e.start || '?'} – ${e.current ? 'now' : e.end || '?'}`} v={`${choiceText(e.title)}, ${choiceText(e.organisation)}`} />
          ))}
          {m.experience.length > 0 && <Row k="Total" v={`${totalExperienceYears(m.experience)} years`} />}
        </Block>
        <Block title={STEPS[3]} step={3} goTo={goTo}>
          <Row k="Category" v={choiceText(el.category) || '—'} />
          <Row k="Disability" v={join([choiceText(el.pwdCertificate), ...el.pwdTypes.map(choiceText)])} />
          <Row k="Ex-Serviceman" v={choiceText(el.exService) || '—'} />
          <Row k="Nationality" v={choiceText(el.nationality) || '—'} />
          <Row k="Domicile" v={choiceText(el.domicile) || '—'} />
        </Block>
        <Block title={STEPS[4]} step={4} goTo={goTo}>
          <Row k="Exams" v={join(m.exams.map((x) => `${choiceText(x.exam)} (${choiceText(x.result)})`))} />
          <Row k="Languages" v={join(m.languages.map((l) => choiceText(l.language)))} />
          <Row k="Certifications" v={join(m.certifications.map((c) => choiceText(c.name)))} />
          <Row k="Skills" v={join(m.skills.map(choiceText))} />
        </Block>
        <Block title={STEPS[5]} step={5} goTo={goTo}>
          <Row k="Publications" v={m.publications.length} />
          <Row k="Awards" v={join(m.awards.map((a) => choiceText(a.name)))} />
          <Row k="Memberships" v={m.memberships.length} />
          <Row k="Patents" v={m.patents.length} />
        </Block>
        <Block title={STEPS[6]} step={6} goTo={goTo}>
          <Row k="Job categories" v={join(m.preferences.jobCategories.map(choiceText))} />
          <Row k="States" v={join(m.preferences.states.map(choiceText))} />
          <Row k="Min. pay level" v={choiceText(m.preferences.minPayLevel) || '—'} />
        </Block>
      </div>
    </div>
  )
}
