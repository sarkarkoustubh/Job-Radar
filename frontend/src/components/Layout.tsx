import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  Briefcase,
  Globe,
  Radar,
  ScanSearch,
  Settings as SettingsIcon,
  ShieldCheck,
  Sparkles,
  UserCheck,
  WifiOff,
} from 'lucide-react'
import { useApp } from '../context/AppContext'

const NAV_ITEMS = [
  { to: '/', label: 'Jobs', icon: Briefcase, end: true },
  { to: '/scan', label: 'Run Scan', icon: ScanSearch, end: false },
  { to: '/coverage', label: 'Coverage Proof', icon: ShieldCheck, end: false },
  { to: '/profile', label: 'Profile', icon: UserCheck, end: false },
  { to: '/websites', label: 'Websites', icon: Globe, end: false },
  { to: '/settings', label: 'Settings', icon: SettingsIcon, end: false },
]

export function Layout({ children }: { children: React.ReactNode }) {
  const { health, backendOffline } = useApp()

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC]">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex h-16 items-center justify-between gap-4">
            <NavLink to="/" className="flex items-center gap-2.5 shrink-0">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
                <Radar className="h-5 w-5" />
              </div>
              <div className="leading-tight">
                <span className="block text-[15px] font-semibold tracking-tight text-slate-900">
                  Job Radar
                </span>
                <span className="block text-[11px] font-medium text-slate-500">
                  Verified Official Tracker
                </span>
              </div>
            </NavLink>

            <nav className="hidden md:flex items-center gap-1" aria-label="Primary">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-slate-900 text-white'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </NavLink>
                )
              })}
            </nav>

            <div className="flex items-center gap-2 shrink-0">
              {backendOffline ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700">
                  <WifiOff className="h-3.5 w-3.5" />
                  API Offline
                </span>
              ) : health?.ai_configured ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
                  <Sparkles className="h-3.5 w-3.5" />
                  Gemini AI Ready
                </span>
              ) : (
                <NavLink
                  to="/settings"
                  className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100 transition-colors"
                  title="Rule-based mode active. Add a Gemini API key in Settings for AI role overviews & enhanced PDF reading."
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Rule Mode
                </NavLink>
              )}
            </div>
          </div>

          {/* Mobile navigation row */}
          <nav className="flex md:hidden items-center gap-1 overflow-x-auto pb-2.5 -mx-1 px-1" aria-label="Mobile">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium whitespace-nowrap transition-colors ${
                      isActive
                        ? 'bg-slate-900 text-white'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
          </nav>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-6xl px-4 sm:px-6 py-6 sm:py-8">
        {children}
      </main>
    </div>
  )
}
