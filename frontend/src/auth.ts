import { useEffect, useState } from 'react'
import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

/** Supabase Auth, when the project is set up; null for local use without accounts. */
export const supabase: SupabaseClient | null = url && anonKey ? createClient(url, anonKey) : null
export const authEnabled = supabase !== null

/** The signed-in user's access token, sent with every API request. */
export async function accessToken(): Promise<string | null> {
  if (!supabase) return null
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token ?? null
}

/** Back to the page the user was on after Google's sign-in screen. */
function returnUrl(): string {
  return window.location.origin + window.location.pathname
}

export async function signInWithGoogle(): Promise<string | null> {
  if (!supabase) return 'Sign-in is not set up.'
  const { error } = await supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: returnUrl() } })
  return error ? error.message : null
}

export async function signInWithEmail(email: string): Promise<string | null> {
  if (!supabase) return 'Sign-in is not set up.'
  const { error } = await supabase.auth.signInWithOtp({ email, options: { emailRedirectTo: returnUrl() } })
  return error ? error.message : null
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

/** The current session, kept up to date (sign-in, sign-out, token refresh). */
export function useSession(): { session: Session | null; loading: boolean } {
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(authEnabled)
  useEffect(() => {
    if (!supabase) return
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      setLoading(false)
    })
    const { data } = supabase.auth.onAuthStateChange((_event, s) => setSession(s))
    return () => data.subscription.unsubscribe()
  }, [])
  return { session, loading }
}
