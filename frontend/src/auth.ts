import { useEffect, useState } from 'react'
import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

/** Supabase Auth, when the project is set up; null for local use without accounts. */
export const supabase: SupabaseClient | null = url && anonKey ? createClient(url, anonKey) : null
export const authEnabled = supabase !== null

export const MIN_PASSWORD = 8

/** The signed-in user's access token, sent with every API request. */
export async function accessToken(): Promise<string | null> {
  if (!supabase) return null
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token ?? null
}

/** Where Supabase sends the user back to (after Google, or from a link in an email). */
function returnUrl(): string {
  return window.location.origin + '/'
}

/** Supabase's English messages, in plainer words where they are unclear. */
function friendly(message: string): string {
  const m = message.toLowerCase()
  if (m.includes('invalid login credentials')) return 'Wrong email or password.'
  if (m.includes('email not confirmed')) return 'Please confirm your email first: open the link we sent you.'
  if (m.includes('rate limit') || m.includes('too many')) return 'Too many attempts. Please wait a few minutes and try again.'
  if (m.includes('user already registered')) return 'An account with this email already exists. Please sign in.'
  return message
}

type Result = { error: string | null; info?: string }

export async function signInWithGoogle(): Promise<Result> {
  if (!supabase) return { error: 'Sign-in is not set up.' }
  // on success the browser goes to Google's sign-in screen and comes back signed in
  const { error } = await supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: returnUrl() } })
  return { error: error ? friendly(error.message) : null }
}

export async function signInWithPassword(email: string, password: string): Promise<Result> {
  if (!supabase) return { error: 'Sign-in is not set up.' }
  const { error } = await supabase.auth.signInWithPassword({ email, password })
  return { error: error ? friendly(error.message) : null }
}

export async function signUpWithPassword(fullName: string, email: string, password: string): Promise<Result> {
  if (!supabase) return { error: 'Sign-up is not set up.' }
  const { data, error } = await supabase.auth.signUp({
    email,
    password,
    options: { emailRedirectTo: returnUrl(), data: { full_name: fullName } },
  })
  if (error) return { error: friendly(error.message) }
  // Supabase does not say an email is taken (so nobody can test which emails have accounts): it returns a user
  // without identities instead
  if (data.user && data.user.identities && data.user.identities.length === 0)
    return { error: 'An account with this email already exists. Please sign in.' }
  if (!data.session)
    return { error: null, info: `We sent a confirmation link to ${email}. Open it to finish signing up.` }
  return { error: null }
}

export async function sendPasswordReset(email: string): Promise<Result> {
  if (!supabase) return { error: 'Sign-in is not set up.' }
  const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: returnUrl() })
  if (error) return { error: friendly(error.message) }
  return { error: null, info: `If ${email} has an account, we sent it a link to choose a new password.` }
}

export async function updatePassword(password: string): Promise<Result> {
  if (!supabase) return { error: 'Sign-in is not set up.' }
  const { error } = await supabase.auth.updateUser({ password })
  return { error: error ? friendly(error.message) : null }
}

// things to wipe from this browser when the user signs out (the job cache registers here)
const onSignOutHandlers: (() => Promise<void> | void)[] = []
export function onSignOut(handler: () => Promise<void> | void): void {
  onSignOutHandlers.push(handler)
}

export async function signOut(): Promise<void> {
  for (const h of onSignOutHandlers) {
    try {
      await h()
    } catch {
      /* clearing a cache must never block signing out */
    }
  }
  await supabase?.auth.signOut()
}

/**
 * The current session, kept up to date (sign-in, sign-out, token refresh). ``recovering`` is true after the user
 * opened a "reset password" link: they are signed in, and must choose a new password first.
 */
export function useSession(): { session: Session | null; loading: boolean; recovering: boolean; doneRecovering: () => void } {
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(authEnabled)
  const [recovering, setRecovering] = useState(false)
  useEffect(() => {
    if (!supabase) return
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      setLoading(false)
    })
    const { data } = supabase.auth.onAuthStateChange((event, s) => {
      setSession(s)
      if (event === 'PASSWORD_RECOVERY') setRecovering(true)
      if (event === 'SIGNED_OUT') setRecovering(false)
    })
    return () => data.subscription.unsubscribe()
  }, [])
  return { session, loading, recovering, doneRecovering: () => setRecovering(false) }
}
