import { Suspense, lazy, useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Welcome } from './pages/Welcome'
import { ProfileFormPage } from './pages/ProfileFormPage'
import { JobsPage } from './pages/JobsPage'
import { JobSitesPage } from './pages/JobSitesPage'
import { Login, SetNewPassword } from './pages/Login'
import { AccountSetup } from './pages/AccountSetup'
import { authEnabled, signOut, useSession } from './auth'
import { ACCOUNT_INCOMPLETE, api } from './api/client'
import type { AccountStatus } from './types/api'
import { forgetOtherUsers } from './searchCache'

// The step-by-step manual form carries large option lists, so it loads only when opened.
const ManualEntry = lazy(() => import('./pages/ManualEntry').then((mod) => ({ default: mod.ManualEntry })))

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="flex min-h-screen items-center justify-center px-4 text-center text-sm text-slate-500">{children}</div>
}

/** With accounts on: sign in, then (once) create the account, then the app. */
export function App() {
  const { session, loading, recovering, doneRecovering } = useSession()
  const [account, setAccount] = useState<AccountStatus | null>(null)
  const [accountError, setAccountError] = useState(false)
  const userId = session?.user.id

  // saved searches in this browser belong to one account: drop any left by someone else
  useEffect(() => {
    if (authEnabled && userId) void forgetOtherUsers(userId).catch(() => undefined)
  }, [userId])

  useEffect(() => {
    if (!authEnabled || !userId) {
      setAccount(null)
      return
    }
    let live = true
    const load = () =>
      api
        .getAccount()
        .then((a) => live && (setAccount(a), setAccountError(false)))
        .catch(() => live && setAccountError(true))
    load()
    window.addEventListener(ACCOUNT_INCOMPLETE, load)
    return () => {
      live = false
      window.removeEventListener(ACCOUNT_INCOMPLETE, load)
    }
  }, [userId])

  if (authEnabled) {
    if (loading) return <Centered>Loading…</Centered>
    if (!session) return <Login />
    if (recovering) return <SetNewPassword onDone={doneRecovering} />
    if (accountError)
      return (
        <Centered>
          <span>
            Could not reach the server.{' '}
            <button type="button" className="font-medium text-indigo-700" onClick={() => window.location.reload()}>
              Try again
            </button>{' '}
            or{' '}
            <button type="button" className="font-medium text-indigo-700" onClick={() => signOut()}>
              sign out
            </button>
            .
          </span>
        </Centered>
      )
    if (!account) return <Centered>Loading your account…</Centered>
    if (!account.complete) return <AccountSetup status={account} onDone={setAccount} />
  }
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Welcome />} />
          <Route path="/profile" element={<ProfileFormPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/sites" element={<JobSitesPage />} />
          <Route
            path="/profile/manual"
            element={
              <Suspense fallback={<p className="text-sm text-slate-500">Loading form…</p>}>
                <ManualEntry />
              </Suspense>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}

export default App
