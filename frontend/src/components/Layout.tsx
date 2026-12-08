import React, { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Home, Radar, UserCheck, WifiOff } from 'lucide-react'
import { api } from '../api/client'

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/profile', label: 'My Profile', icon: UserCheck, end: false },
]

export function Layout({ children }: { children: React.ReactNode }) {
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    api
      .health()
      .then(() => setOffline(false))
      .catch(() => setOffline(true))
  }, [])

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC]">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <div className="flex h-16 items-center justify-between gap-4">
            <NavLink to="/" className="flex items-center gap-2.5 shrink-0">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
                <Radar className="h-5 w-5" />
              </div>
              <span className="text-[15px] font-semibold tracking-tight text-slate-900">Job Radar</span>
            </NavLink>

            <div className="flex items-center gap-3">
              {offline && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700">
                  <WifiOff className="h-3.5 w-3.5" />
                  Server offline
                </span>
              )}
              <nav className="flex items-center gap-1" aria-label="Primary">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        `inline-flex items-center gap-1.5 rounded-lg px-2.5 sm:px-3 py-2 text-sm font-medium transition-colors ${
                          isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4" />
                      <span className="hidden sm:inline">{item.label}</span>
                    </NavLink>
                  )
                })}
              </nav>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-5xl px-4 sm:px-6 py-6 sm:py-10">{children}</main>
    </div>
  )
}
