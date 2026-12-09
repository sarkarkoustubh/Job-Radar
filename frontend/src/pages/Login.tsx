import { useState } from 'react'
import { Eye, EyeOff, Loader2, Radar } from 'lucide-react'
import { MIN_PASSWORD, sendPasswordReset, signInWithGoogle, signInWithPassword, signUpWithPassword, updatePassword } from '../auth'

function GoogleIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-5 w-5" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C36.9 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  )
}

function PasswordInput({
  id,
  value,
  onChange,
  autoComplete,
}: {
  id: string
  value: string
  onChange: (v: string) => void
  autoComplete: string
}) {
  const [show, setShow] = useState(false)
  return (
    <div className="relative">
      <input
        id={id}
        type={show ? 'text' : 'password'}
        autoComplete={autoComplete}
        className="input-field pr-10"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required
      />
      <button
        type="button"
        className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-700"
        onClick={() => setShow((s) => !s)}
        aria-label={show ? 'Hide password' : 'Show password'}
      >
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  )
}

function Shell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-900 text-white">
            <Radar className="h-6 w-6" />
          </span>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
          <p className="mt-1 text-sm text-slate-600">{subtitle}</p>
        </div>
        <div className="card space-y-4 p-6">{children}</div>
      </div>
    </div>
  )
}

function Message({ error, info }: { error: string | null; info: string | null }) {
  if (error)
    return (
      <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800" role="alert">
        {error}
      </p>
    )
  if (info)
    return (
      <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">
        {info}
      </p>
    )
  return null
}

type Mode = 'signin' | 'signup' | 'forgot'

/** Sign in or create an account: with Google, or with an email and password. */
export function Login() {
  const [mode, setMode] = useState<Mode>('signin')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState<'google' | 'form' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  function go(next: Mode) {
    setMode(next)
    setError(null)
    setInfo(null)
    setPassword('')
    setConfirm('')
  }

  async function google() {
    setBusy('google')
    setError(null)
    const r = await signInWithGoogle()
    if (r.error) {
      setError(r.error)
      setBusy(null)
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setInfo(null)
    if (mode === 'signup') {
      if (name.trim().length < 2) return setError('Enter your full name.')
      if (password.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters for the password.`)
      if (password !== confirm) return setError('The two passwords are not the same.')
    }
    setBusy('form')
    const r =
      mode === 'signin'
        ? await signInWithPassword(email.trim(), password)
        : mode === 'signup'
          ? await signUpWithPassword(name.trim(), email.trim(), password)
          : await sendPasswordReset(email.trim())
    setBusy(null)
    setError(r.error)
    setInfo(r.info ?? null)
  }

  const title = mode === 'signup' ? 'Create your account' : mode === 'forgot' ? 'Reset your password' : 'Sign in to Job Radar'
  const subtitle =
    mode === 'forgot'
      ? 'We will email you a link to choose a new password.'
      : 'Your profile, searches and alerts are kept for your account.'

  return (
    <Shell title={title} subtitle={subtitle}>
      {mode !== 'forgot' && (
        <>
          <div className="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium" role="tablist">
            {(['signin', 'signup'] as const).map((m) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={mode === m}
                onClick={() => go(m)}
                className={`rounded-md py-1.5 transition-colors ${mode === m ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
              >
                {m === 'signin' ? 'Sign in' : 'Sign up'}
              </button>
            ))}
          </div>

          <button type="button" className="btn-secondary w-full justify-center py-2.5" onClick={google} disabled={busy !== null}>
            {busy === 'google' ? <Loader2 className="h-5 w-5 animate-spin" /> : <GoogleIcon />}
            {mode === 'signup' ? 'Sign up with Google' : 'Continue with Google'}
          </button>

          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span className="h-px flex-1 bg-slate-200" />
            or with your email
            <span className="h-px flex-1 bg-slate-200" />
          </div>
        </>
      )}

      <form onSubmit={submit} className="space-y-3">
        {mode === 'signup' && (
          <div>
            <label className="label-text" htmlFor="auth-name">
              Full name
            </label>
            <input id="auth-name" autoComplete="name" className="input-field mt-1" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
        )}
        <div>
          <label className="label-text" htmlFor="auth-email">
            Email
          </label>
          <input
            id="auth-email"
            type="email"
            autoComplete="email"
            className="input-field mt-1"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        {mode !== 'forgot' && (
          <div>
            <div className="flex items-baseline justify-between">
              <label className="label-text" htmlFor="auth-password">
                Password
              </label>
              {mode === 'signin' && (
                <button type="button" className="text-xs font-medium text-indigo-700 hover:text-indigo-900" onClick={() => go('forgot')}>
                  Forgot password?
                </button>
              )}
            </div>
            <div className="mt-1">
              <PasswordInput
                id="auth-password"
                value={password}
                onChange={setPassword}
                autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
              />
            </div>
            {mode === 'signup' && <p className="mt-1 text-xs text-slate-500">At least {MIN_PASSWORD} characters.</p>}
          </div>
        )}
        {mode === 'signup' && (
          <div>
            <label className="label-text" htmlFor="auth-confirm">
              Confirm password
            </label>
            <div className="mt-1">
              <PasswordInput id="auth-confirm" value={confirm} onChange={setConfirm} autoComplete="new-password" />
            </div>
          </div>
        )}

        <Message error={error} info={info} />

        <button type="submit" className="btn-accent w-full justify-center" disabled={busy !== null}>
          {busy === 'form' && <Loader2 className="h-4 w-4 animate-spin" />}
          {mode === 'signin' ? 'Sign in' : mode === 'signup' ? 'Create account' : 'Send reset link'}
        </button>
      </form>

      <p className="text-center text-sm text-slate-600">
        {mode === 'signin' ? (
          <>
            New here?{' '}
            <button type="button" className="font-medium text-indigo-700 hover:text-indigo-900" onClick={() => go('signup')}>
              Create an account
            </button>
          </>
        ) : (
          <>
            {mode === 'signup' ? 'Already have an account? ' : 'Remembered it? '}
            <button type="button" className="font-medium text-indigo-700 hover:text-indigo-900" onClick={() => go('signin')}>
              Sign in
            </button>
          </>
        )}
      </p>
    </Shell>
  )
}

/** After opening a "reset password" link: choose the new password. */
export function SetNewPassword({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (password.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters.`)
    if (password !== confirm) return setError('The two passwords are not the same.')
    setBusy(true)
    const r = await updatePassword(password)
    setBusy(false)
    if (r.error) setError(r.error)
    else onDone()
  }

  return (
    <Shell title="Choose a new password" subtitle="You will use it the next time you sign in with your email.">
      <form onSubmit={submit} className="space-y-3">
        <div>
          <label className="label-text" htmlFor="new-password">
            New password
          </label>
          <div className="mt-1">
            <PasswordInput id="new-password" value={password} onChange={setPassword} autoComplete="new-password" />
          </div>
        </div>
        <div>
          <label className="label-text" htmlFor="new-confirm">
            Confirm new password
          </label>
          <div className="mt-1">
            <PasswordInput id="new-confirm" value={confirm} onChange={setConfirm} autoComplete="new-password" />
          </div>
        </div>
        <Message error={error} info={null} />
        <button type="submit" className="btn-accent w-full justify-center" disabled={busy}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}
          Save new password
        </button>
      </form>
    </Shell>
  )
}
