import { useState } from 'react'
import { Loader2, LogOut, Radar } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { signOut } from '../auth'
import type { AccountDetails, AccountStatus } from '../types/api'

const GENDER_LABELS: Record<string, string> = { Male: 'Male', Female: 'Female', Other: 'Other', PreferNotToSay: 'Prefer not to say' }

/** FastAPI's 422 list → one readable line per field. */
function readErrors(err: unknown): string[] {
  if (err instanceof ApiError) {
    try {
      const list = JSON.parse(err.detail) as { msg?: string }[]
      if (Array.isArray(list)) return list.map((e) => (e.msg ?? '').replace(/^Value error, /, '')).filter(Boolean)
    } catch {
      /* a plain message */
    }
    return [err.detail]
  }
  return ['Could not save. Please try again.']
}

function maxBirthDate(): string {
  const d = new Date()
  d.setFullYear(d.getFullYear() - 14)
  return d.toISOString().slice(0, 10)
}

/**
 * Asked once, right after the first sign-in (email or Google). The rest of the app opens only after this is
 * saved; the server checks it too.
 */
export function AccountSetup({ status, onDone }: { status: AccountStatus; onDone: (s: AccountStatus) => void }) {
  const prev = status.account
  const [d, setD] = useState<AccountDetails>({
    fullName: prev?.fullName ?? status.suggestedName ?? '',
    phoneNumber: prev?.phoneNumber ?? '',
    dateOfBirth: prev?.dateOfBirth ?? '',
    gender: prev?.gender ?? '',
    state: prev?.state ?? '',
    city: prev?.city ?? '',
    highestQualification: prev?.highestQualification ?? '',
  })
  const [terms, setTerms] = useState(false)
  const [busy, setBusy] = useState(false)
  const [errors, setErrors] = useState<string[]>([])
  const set = (patch: Partial<AccountDetails>) => setD((x) => ({ ...x, ...patch }))
  const { states, genders, qualifications } = status.options

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setErrors([])
    try {
      onDone(await api.saveAccount({ ...d, city: d.city?.trim() || null, acceptedTerms: terms }))
    } catch (err) {
      setErrors(readErrors(err))
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-start justify-center bg-slate-50 px-4 py-10 sm:items-center">
      <div className="w-full max-w-lg">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-900 text-white">
            <Radar className="h-6 w-6" />
          </span>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900">Create your account</h1>
          <p className="mt-1 text-sm text-slate-600">
            A few details to set up your account{status.email ? ` for ${status.email}` : ''}. You can add the rest of your profile
            later.
          </p>
        </div>

        <form onSubmit={submit} className="card space-y-4 p-6">
          <div>
            <label className="label-text" htmlFor="acc-name">
              Full name <span className="text-rose-600">*</span>
            </label>
            <input
              id="acc-name"
              autoComplete="name"
              className="input-field mt-1"
              value={d.fullName}
              onChange={(e) => set({ fullName: e.target.value })}
              maxLength={100}
              required
            />
            <p className="mt-1 text-xs text-slate-500">As written on your certificates.</p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text" htmlFor="acc-phone">
                Mobile number <span className="text-rose-600">*</span>
              </label>
              <div className="mt-1 flex">
                <span className="inline-flex items-center rounded-l-lg border border-r-0 border-slate-200 bg-slate-50 px-3 text-sm text-slate-500">
                  +91
                </span>
                <input
                  id="acc-phone"
                  type="tel"
                  inputMode="numeric"
                  autoComplete="tel-national"
                  className="input-field rounded-l-none"
                  placeholder="98765 43210"
                  value={d.phoneNumber}
                  onChange={(e) => set({ phoneNumber: e.target.value })}
                  required
                />
              </div>
            </div>
            <div>
              <label className="label-text" htmlFor="acc-dob">
                Date of birth <span className="text-rose-600">*</span>
              </label>
              <input
                id="acc-dob"
                type="date"
                autoComplete="bday"
                className="input-field mt-1"
                max={maxBirthDate()}
                value={d.dateOfBirth}
                onChange={(e) => set({ dateOfBirth: e.target.value })}
                required
              />
            </div>
          </div>

          <fieldset>
            <legend className="label-text">
              Gender <span className="text-rose-600">*</span>
            </legend>
            <div className="mt-1 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {genders.map((g) => (
                <label
                  key={g}
                  className={`flex cursor-pointer items-center justify-center rounded-lg border px-2 py-2 text-sm ${
                    d.gender === g ? 'border-indigo-600 bg-indigo-50 font-medium text-indigo-900' : 'border-slate-200 text-slate-700 hover:border-slate-300'
                  }`}
                >
                  <input type="radio" name="gender" className="sr-only" checked={d.gender === g} onChange={() => set({ gender: g as AccountDetails['gender'] })} required />
                  {GENDER_LABELS[g] ?? g}
                </label>
              ))}
            </div>
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text" htmlFor="acc-state">
                State / UT <span className="text-rose-600">*</span>
              </label>
              <select id="acc-state" className="input-field mt-1" value={d.state} onChange={(e) => set({ state: e.target.value })} required>
                <option value="">Choose…</option>
                {states.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text" htmlFor="acc-city">
                City
              </label>
              <input
                id="acc-city"
                autoComplete="address-level2"
                className="input-field mt-1"
                value={d.city ?? ''}
                onChange={(e) => set({ city: e.target.value })}
                maxLength={100}
              />
            </div>
          </div>

          <div>
            <label className="label-text" htmlFor="acc-qual">
              Highest qualification <span className="text-rose-600">*</span>
            </label>
            <select
              id="acc-qual"
              className="input-field mt-1"
              value={d.highestQualification}
              onChange={(e) => set({ highestQualification: e.target.value })}
              required
            >
              <option value="">Choose…</option>
              {qualifications.map((q) => (
                <option key={q} value={q}>
                  {q}
                </option>
              ))}
            </select>
          </div>

          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              checked={terms}
              onChange={(e) => setTerms(e.target.checked)}
              required
            />
            <span>
              I agree that Job Radar stores these details to set up my account and check job eligibility.
            </span>
          </label>

          {errors.length > 0 && (
            <ul className="space-y-0.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800" role="alert">
              {errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          )}

          <button type="submit" className="btn-accent w-full justify-center" disabled={busy}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            Create my account
          </button>
          <button type="button" className="btn-ghost w-full justify-center text-sm" onClick={() => signOut()}>
            <LogOut className="h-4 w-4" />
            Not you? Sign out
          </button>
        </form>
      </div>
    </div>
  )
}
