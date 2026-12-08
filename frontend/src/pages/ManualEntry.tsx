import { type ComponentType, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, ArrowRight, Check, RotateCcw, Save } from 'lucide-react'
import { api } from '../api/client'
import type { FullProfile, ManualProfile } from '../types/manualProfile'
import {
  STEPS,
  draftKey,
  emptyManualProfile,
  hydrate,
  toWhatIWant,
  toWhoIAm,
  validateAll,
  validateStep,
  type Errors,
} from '../utils/manualProfile'
import type { StepProps } from '../components/manual/fields'
import { PersonalStep } from '../components/manual/PersonalStep'
import { EducationStep } from '../components/manual/EducationStep'
import { ExperienceStep } from '../components/manual/ExperienceStep'
import { EligibilityStep } from '../components/manual/EligibilityStep'
import { ExamsSkillsStep } from '../components/manual/ExamsSkillsStep'
import { AchievementsStep } from '../components/manual/AchievementsStep'
import { PreferencesStep } from '../components/manual/PreferencesStep'
import { ReviewStep } from '../components/manual/ReviewStep'

const STEP_COMPONENTS: ComponentType<StepProps>[] = [
  PersonalStep,
  EducationStep,
  ExperienceStep,
  EligibilityStep,
  ExamsSkillsStep,
  AchievementsStep,
  PreferencesStep,
]
const REVIEW = STEPS.length - 1

interface Draft {
  m: ManualProfile
  step: number
  profileName: string
}

function readDraft(key: string): Draft | null {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return null
    const d = JSON.parse(raw) as Partial<Draft>
    return { m: hydrate(d.m), step: Math.min(Math.max(Number(d.step) || 0, 0), REVIEW), profileName: d.profileName ?? '' }
  } catch {
    return null
  }
}

export function ManualEntry() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  // The app keeps one default profile; ?profile=<id> picks another one.
  const requestedId = params.get('profile') ? Number(params.get('profile')) : null
  const [editing, setEditing] = useState<FullProfile | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const key = draftKey(editing?.id ?? null)

  const [m, setM] = useState<ManualProfile>(emptyManualProfile)
  const [step, setStep] = useState(0)
  const [profileName, setProfileName] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [maxVisited, setMaxVisited] = useState(0)
  const [restored, setRestored] = useState(false)
  const [ready, setReady] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const topRef = useRef<HTMLDivElement>(null)

  // Load once: an unsaved draft wins, then the details saved on the profile, then an empty form.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const id = requestedId ?? (await api.listProfiles())[0]?.id
        if (id === undefined) throw new Error('No profile found.')
        const profile = await api.getProfile(id)
        if (cancelled) return
        setEditing(profile)
        const draft = readDraft(draftKey(profile.id))
        const saved = profile.who_i_am?.manual_details
        if (draft) {
          setM(draft.m)
          setStep(draft.step)
          setMaxVisited(draft.step)
          setProfileName(draft.profileName || profile.name)
          setRestored(true)
        } else {
          setM(saved ? hydrate(saved) : emptyManualProfile())
          setProfileName(profile.name)
          if (saved) setMaxVisited(REVIEW)
        }
        setReady(true)
      } catch (err) {
        if (!cancelled) setLoadError(err instanceof Error ? err.message : 'Could not load your profile.')
      }
    })()
    return () => {
      cancelled = true
    }
  }, [requestedId])

  // Auto-save the draft (debounced).
  useEffect(() => {
    if (!ready) return
    const t = setTimeout(() => localStorage.setItem(key, JSON.stringify({ m, step, profileName } satisfies Draft)), 400)
    return () => clearTimeout(t)
  }, [m, step, profileName, ready, key])

  const update = (fn: (x: ManualProfile) => ManualProfile) => setM((x) => fn(x))

  const goTo = (s: number) => {
    setStep(s)
    setErrors({})
    setMaxVisited((v) => Math.max(v, s))
    topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const next = () => {
    const errs = validateStep(step, m)
    setErrors(errs)
    if (Object.keys(errs).length) {
      requestAnimationFrame(() => document.querySelector('.text-rose-600')?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
      return
    }
    goTo(step + 1)
  }

  // Jumping ahead in the stepper is allowed only up to steps already reached, and only if this step is valid.
  const jump = (s: number) => {
    if (s === step) return
    if (s < step) return goTo(s)
    if (s > maxVisited) return
    const errs = validateStep(step, m)
    setErrors(errs)
    if (!Object.keys(errs).length) goTo(s)
  }

  const startOver = () => {
    if (!window.confirm('Clear everything you have entered on this form?')) return
    localStorage.removeItem(key)
    setM(emptyManualProfile())
    setStep(0)
    setMaxVisited(0)
    setErrors({})
    setRestored(false)
  }

  const save = async () => {
    setSaveError(null)
    const bad = validateAll(m)
    if (bad) {
      goTo(bad.step)
      setErrors(bad.errors)
      setSaveError(`Please fix the highlighted fields in “${STEPS[bad.step]}”.`)
      return
    }
    if (!profileName.trim()) {
      setErrors({ profileName: 'Give this profile a name.' })
      return
    }
    if (!editing) return
    setSaving(true)
    try {
      const saved = await api.updateProfile(editing.id, {
        name: profileName.trim(),
        mode: m.preferences.matchMode,
        who_i_am: toWhoIAm(m),
        what_i_want: toWhatIWant(m, editing.what_i_want),
      })
      localStorage.removeItem(key)
      navigate('/', { state: { saved: saved.name } })
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Could not save the profile.')
    } finally {
      setSaving(false)
    }
  }

  if (loadError) {
    return <p className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{loadError}</p>
  }
  if (!ready) {
    return <p className="text-sm text-slate-500">Loading…</p>
  }

  const StepComponent = STEP_COMPONENTS[step]
  const progress = Math.round((step / REVIEW) * 100)

  return (
    <div ref={topRef} className="mx-auto max-w-4xl space-y-6 scroll-mt-20">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link to="/" className="text-xs font-medium text-indigo-600 hover:underline">
            ← Back to start
          </Link>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">
            {editing?.who_i_am?.manual_details ? "Edit your details" : "Fill in your details"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Fields marked <span className="text-rose-500">*</span> are required. Your progress is saved on this device as you type.
          </p>
        </div>
        <button type="button" onClick={startOver} className="btn-ghost w-fit text-slate-500">
          <RotateCcw className="h-4 w-4" /> Start over
        </button>
      </div>

      {restored && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
          <span>We restored the details you entered earlier.</span>
          <button type="button" className="text-xs font-medium hover:underline" onClick={() => setRestored(false)}>
            Dismiss
          </button>
        </div>
      )}

      {/* Stepper */}
      <nav aria-label="Form steps" className="card p-4">
        <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-indigo-500 transition-all" style={{ width: `${progress}%` }} />
        </div>
        <ol className="flex flex-wrap gap-1.5">
          {STEPS.map((label, i) => {
            const done = i < step || (i <= maxVisited && i !== step)
            const reachable = i <= maxVisited
            return (
              <li key={label}>
                <button
                  type="button"
                  onClick={() => jump(i)}
                  disabled={!reachable}
                  aria-current={i === step ? 'step' : undefined}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                    i === step
                      ? 'bg-indigo-600 text-white'
                      : done
                        ? 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                        : 'bg-slate-100 text-slate-400'
                  }`}
                >
                  {done ? <Check className="h-3 w-3" /> : <span>{i + 1}</span>}
                  {label}
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      {saveError && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{saveError}</span>
        </div>
      )}

      {step === REVIEW ? (
        <ReviewStep m={m} update={update} errors={errors} profileName={profileName} setProfileName={setProfileName} goTo={goTo} />
      ) : (
        <StepComponent m={m} update={update} errors={errors} />
      )}

      <div className="sticky bottom-0 z-20 -mx-1 flex items-center justify-between gap-3 border-t border-slate-200 bg-[#F8FAFC]/95 px-1 py-3 backdrop-blur">
        <button type="button" className="btn-secondary" onClick={() => goTo(step - 1)} disabled={step === 0}>
          <ArrowLeft className="h-4 w-4" /> Back
        </button>
        <span className="text-xs text-slate-500">
          Step {step + 1} of {STEPS.length}
        </span>
        {step === REVIEW ? (
          <button type="button" className="btn-accent px-6" onClick={save} disabled={saving}>
            <Save className="h-4 w-4" /> {saving ? 'Saving…' : "Save profile"}
          </button>
        ) : (
          <button type="button" className="btn-accent" onClick={next}>
            {step === REVIEW - 1 ? 'Review' : 'Next'} <ArrowRight className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  )
}
