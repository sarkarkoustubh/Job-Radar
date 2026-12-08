import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppProvider } from './context/AppContext'
import { Layout } from './components/Layout'
import { JobsList } from './pages/JobsList'
import { JobDetail } from './pages/JobDetail'
import { RunScan } from './pages/RunScan'
import { Coverage } from './pages/Coverage'
import { Profile } from './pages/Profile'
import { Websites } from './pages/Websites'
import { Settings } from './pages/Settings'

export function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<JobsList />} />
            <Route path="/jobs/:id" element={<JobDetail />} />
            <Route path="/scan" element={<RunScan />} />
            <Route path="/coverage" element={<Coverage />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/websites" element={<Websites />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </AppProvider>
    </BrowserRouter>
  )
}

export default App
