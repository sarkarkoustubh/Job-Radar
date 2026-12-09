import { Suspense, lazy } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Welcome } from './pages/Welcome'
import { ProfileFormPage } from './pages/ProfileFormPage'
import { JobsPage } from './pages/JobsPage'
import { Login } from './pages/Login'
import { authEnabled, useSession } from './auth'

// The step-by-step manual form carries large option lists, so it loads only when opened.
const ManualEntry = lazy(() => import('./pages/ManualEntry').then((mod) => ({ default: mod.ManualEntry })))

export function App() {
  const { session, loading } = useSession()
  if (authEnabled && loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Loading…</div>
  }
  if (authEnabled && !session) return <Login />
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Welcome />} />
          <Route path="/profile" element={<ProfileFormPage />} />
          <Route path="/jobs" element={<JobsPage />} />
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
