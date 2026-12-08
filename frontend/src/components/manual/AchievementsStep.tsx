import {
  AUTHOR_ROLES,
  AWARD_LEVELS,
  AWARD_NAMES,
  AWARD_TYPES,
  MEMBERSHIP_ORGS,
  MEMBERSHIP_TYPES,
  NCC_CERTIFICATES,
  NSS_STATUSES,
  PATENT_JURISDICTIONS,
  PATENT_ROLES,
  PATENT_STATUSES,
  PUBLICATION_INDEXING,
  PUBLICATION_TYPES,
  SPORTS,
  SPORTS_LEVELS,
} from '../../data/profileOptions'
import type { AwardEntry, MembershipEntry, PatentEntry, PublicationEntry } from '../../types/manualProfile'
import { is, newId } from '../../utils/manualProfile'
import { AddButton, EntryCard, Field, Grid, Section, TextInput, patchItem, yearOptions, type StepProps } from './fields'
import { Select } from './OptionPicker'

const MAX = 50

export function AchievementsStep({ m, update, errors }: StepProps) {
  const patchPub = (id: string, p: Partial<PublicationEntry>) => update((x) => ({ ...x, publications: patchItem(x.publications, id, p) }))
  const patchAward = (id: string, p: Partial<AwardEntry>) => update((x) => ({ ...x, awards: patchItem(x.awards, id, p) }))
  const patchMem = (id: string, p: Partial<MembershipEntry>) => update((x) => ({ ...x, memberships: patchItem(x.memberships, id, p) }))
  const patchPat = (id: string, p: Partial<PatentEntry>) => update((x) => ({ ...x, patents: patchItem(x.patents, id, p) }))
  const setAct = (p: Partial<typeof m.activities>) => update((x) => ({ ...x, activities: { ...x.activities, ...p } }))
  const year = (v: string) => (v ? { value: v } : null)
  const a = m.activities

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-500">Everything on this page is optional. It helps for faculty, research and sports-quota posts.</p>

      <Section title="Publications">
        {m.publications.map((p, i) => (
          <EntryCard key={p.id} title={`Publication ${i + 1}`} onRemove={() => update((x) => ({ ...x, publications: x.publications.filter((e) => e.id !== p.id) }))}>
            <Grid>
              <Field label="Title" required error={errors[`publications.${i}.title`]} className="sm:col-span-2">
                <TextInput value={p.title} onChange={(v) => patchPub(p.id, { title: v })} maxLength={300} invalid={!!errors[`publications.${i}.title`]} />
              </Field>
              <Field label="Journal / conference / publisher">
                <TextInput value={p.venue} onChange={(v) => patchPub(p.id, { venue: v })} maxLength={200} />
              </Field>
              <Field label="Type">
                <Select source={PUBLICATION_TYPES} value={p.type} onChange={(v) => patchPub(p.id, { type: v })} />
              </Field>
              <Field label="Indexing">
                <Select source={PUBLICATION_INDEXING} value={p.indexing} onChange={(v) => patchPub(p.id, { indexing: v })} />
              </Field>
              <Field label="Your role">
                <Select source={AUTHOR_ROLES} value={p.role} onChange={(v) => patchPub(p.id, { role: v })} allowOther={false} />
              </Field>
              <Field label="Year">
                <Select source={yearOptions()} value={year(p.year)} onChange={(v) => patchPub(p.id, { year: v?.value ?? '' })} allowOther={false} />
              </Field>
              <Field label="DOI or link">
                <TextInput value={p.link} onChange={(v) => patchPub(p.id, { link: v })} maxLength={300} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add a publication"
          disabled={m.publications.length >= MAX}
          onClick={() => update((x) => ({ ...x, publications: [...x.publications, { id: newId(), title: '', venue: '', year: '', type: null, indexing: null, role: null, link: '' }] }))}
        />
      </Section>

      <Section title="Awards and fellowships">
        {m.awards.map((w, i) => (
          <EntryCard key={w.id} title={`Award ${i + 1}`} onRemove={() => update((x) => ({ ...x, awards: x.awards.filter((e) => e.id !== w.id) }))}>
            <Grid>
              <Field label="Award / fellowship" required error={errors[`awards.${i}.name`]}>
                <Select source={AWARD_NAMES} value={w.name} onChange={(v) => patchAward(w.id, { name: v })} invalid={!!errors[`awards.${i}.name`]} />
              </Field>
              <Field label="Type">
                <Select source={AWARD_TYPES} value={w.type} onChange={(v) => patchAward(w.id, { type: v })} />
              </Field>
              <Field label="Level">
                <Select source={AWARD_LEVELS} value={w.level} onChange={(v) => patchAward(w.id, { level: v })} allowOther={false} />
              </Field>
              <Field label="Awarded by">
                <TextInput value={w.issuer} onChange={(v) => patchAward(w.id, { issuer: v })} maxLength={150} />
              </Field>
              <Field label="Year">
                <Select source={yearOptions()} value={year(w.year)} onChange={(v) => patchAward(w.id, { year: v?.value ?? '' })} allowOther={false} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add an award"
          disabled={m.awards.length >= MAX}
          onClick={() => update((x) => ({ ...x, awards: [...x.awards, { id: newId(), name: null, type: null, level: null, issuer: '', year: '' }] }))}
        />
      </Section>

      <Section title="Professional memberships">
        {m.memberships.map((s, i) => (
          <EntryCard key={s.id} title={`Membership ${i + 1}`} onRemove={() => update((x) => ({ ...x, memberships: x.memberships.filter((e) => e.id !== s.id) }))}>
            <Grid>
              <Field label="Organisation" required error={errors[`memberships.${i}.organisation`]}>
                <Select source={MEMBERSHIP_ORGS} value={s.organisation} onChange={(v) => patchMem(s.id, { organisation: v })} invalid={!!errors[`memberships.${i}.organisation`]} />
              </Field>
              <Field label="Membership type">
                <Select source={MEMBERSHIP_TYPES} value={s.type} onChange={(v) => patchMem(s.id, { type: v })} />
              </Field>
              <Field label="Member since">
                <Select source={yearOptions()} value={year(s.since)} onChange={(v) => patchMem(s.id, { since: v?.value ?? '' })} allowOther={false} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add a membership"
          disabled={m.memberships.length >= 20}
          onClick={() => update((x) => ({ ...x, memberships: [...x.memberships, { id: newId(), organisation: null, type: null, since: '' }] }))}
        />
      </Section>

      <Section title="Patents">
        {m.patents.map((p, i) => (
          <EntryCard key={p.id} title={`Patent ${i + 1}`} onRemove={() => update((x) => ({ ...x, patents: x.patents.filter((e) => e.id !== p.id) }))}>
            <Grid>
              <Field label="Title" required error={errors[`patents.${i}.title`]} className="sm:col-span-2">
                <TextInput value={p.title} onChange={(v) => patchPat(p.id, { title: v })} maxLength={300} invalid={!!errors[`patents.${i}.title`]} />
              </Field>
              <Field label="Application / patent number">
                <TextInput value={p.number} onChange={(v) => patchPat(p.id, { number: v })} maxLength={60} />
              </Field>
              <Field label="Jurisdiction">
                <Select source={PATENT_JURISDICTIONS} value={p.jurisdiction} onChange={(v) => patchPat(p.id, { jurisdiction: v })} />
              </Field>
              <Field label="Status">
                <Select source={PATENT_STATUSES} value={p.status} onChange={(v) => patchPat(p.id, { status: v })} allowOther={false} />
              </Field>
              <Field label="Your role">
                <Select source={PATENT_ROLES} value={p.role} onChange={(v) => patchPat(p.id, { role: v })} allowOther={false} />
              </Field>
              <Field label="Year">
                <Select source={yearOptions()} value={year(p.year)} onChange={(v) => patchPat(p.id, { year: v?.value ?? '' })} allowOther={false} />
              </Field>
            </Grid>
          </EntryCard>
        ))}
        <AddButton
          label="Add a patent"
          disabled={m.patents.length >= 20}
          onClick={() => update((x) => ({ ...x, patents: [...x.patents, { id: newId(), title: '', number: '', jurisdiction: null, status: null, role: null, year: '' }] }))}
        />
      </Section>

      <Section title="NCC, NSS and sports">
        <Grid>
          <Field label="NCC certificate">
            <Select source={NCC_CERTIFICATES} value={a.ncc} onChange={(v) => setAct({ ncc: v })} allowOther={false} />
          </Field>
          <Field label="NSS">
            <Select source={NSS_STATUSES} value={a.nss} onChange={(v) => setAct({ nss: v })} allowOther={false} />
          </Field>
          <Field label="Highest sports level">
            <Select source={SPORTS_LEVELS} value={a.sportsLevel} onChange={(v) => setAct({ sportsLevel: v, ...(is(v, 'None') ? { sport: null } : {}) })} allowOther={false} />
          </Field>
          {a.sportsLevel && !is(a.sportsLevel, 'None') && (
            <Field label="Sport">
              <Select source={SPORTS} value={a.sport} onChange={(v) => setAct({ sport: v })} />
            </Field>
          )}
        </Grid>
      </Section>

      <Section title="Anything else">
        <Field label="Additional information" error={errors['additionalInfo']} hint={`${m.additionalInfo.length}/1000`}>
          <textarea
            className="input-field min-h-[96px]"
            maxLength={1000}
            value={m.additionalInfo}
            onChange={(e) => update((x) => ({ ...x, additionalInfo: e.target.value }))}
          />
        </Field>
      </Section>
    </div>
  )
}
