import React, { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { Bell, Briefcase, Globe2, Home, LogOut, Moon, PanelLeftClose, PanelLeftOpen, Radar, Settings, Sun, UserCheck, WifiOff } from 'lucide-react'
import { api } from '../api/client'
import { authEnabled, signOut, useSession } from '../auth'
import { UserAvatar, userName } from './UserAvatar'
import { useTheme } from '../theme'
import { useAlertAction } from '../pageActions'

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/profile', label: 'My Profile', icon: UserCheck, end: false },
  { to: '/jobs', label: 'Find Jobs', icon: Briefcase, end: false },
  { to: '/sites', label: 'More Job Sites', icon: Globe2, end: false },
]

/** Light / dark switch for the sidebar. */
function ThemeButton({ collapsed }: { collapsed: boolean }) {
  const [theme, setTheme] = useTheme()
  const dark = theme === 'dark'
  const label = dark ? 'Light mode' : 'Dark mode'
  return (
    <button
      type="button"
      onClick={() => setTheme(dark ? 'light' : 'dark')}
      className={`flex w-full items-center rounded-lg py-2 text-sm text-slate-500 hover:bg-slate-100 hover:text-slate-800 ${
        collapsed ? 'justify-center' : 'gap-3 px-3'
      }`}
      title={`Switch to ${label.toLowerCase()}`}
      aria-label={`Switch to ${label.toLowerCase()}`}
    >
      {dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
      {!collapsed && label}
    </button>
  )
}

/** Settings menu: alerts for the search on screen, and the look of the app. */
function SettingsMenu({ collapsed }: { collapsed: boolean }) {
  const [open, setOpen] = useState(false)
  const [theme, setTheme] = useTheme()
  const alert = useAlertAction()
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false)
    const key = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    window.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('mousedown', close)
      window.removeEventListener('keydown', key)
    }
  }, [open])

  const why = alert ? alert.unavailable : 'Run a search on Find Jobs first, then save it as an alert here.'
  return (
    <div className="relative" ref={box}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={`flex w-full items-center rounded-lg py-2 text-sm text-slate-500 hover:bg-slate-100 hover:text-slate-800 ${
          collapsed ? 'justify-center' : 'gap-3 px-3'
        } ${open ? 'bg-slate-100 text-slate-800' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        title="Settings"
      >
        <Settings className="h-[18px] w-[18px]" />
        {!collapsed && 'Settings'}
      </button>
      {open && (
        <div
          role="menu"
          className="card absolute bottom-0 left-full z-50 ml-2 w-72 space-y-3 p-3 text-sm"
        >
          <div>
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Job alerts</p>
            <button
              type="button"
              role="menuitem"
              className="btn-secondary w-full justify-start py-1.5 text-xs"
              disabled={!!why}
              onClick={() => {
                alert?.run()
                setOpen(false)
              }}
            >
              <Bell className="h-3.5 w-3.5" />
              Get alerts for this search
            </button>
            <p className="mt-1 text-xs text-slate-500">
              {why ?? 'Saves the search on screen and tells you when new jobs match it.'}
            </p>
          </div>
          <div>
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Appearance</p>
            <div className="grid grid-cols-2 gap-1 rounded-lg border border-slate-200 p-0.5" role="group" aria-label="Appearance">
              {(['light', 'dark'] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  aria-pressed={theme === t}
                  onClick={() => setTheme(t)}
                  className={`inline-flex items-center justify-center gap-1.5 rounded-md py-1 text-xs font-medium ${
                    theme === t ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {t === 'light' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
                  {t === 'light' ? 'Light' : 'Dark'}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

/** Fired by the jobs page when alerts change, so the badge updates at once. */
export const ALERTS_CHANGED = 'job-alerts-changed'
const ALERT_POLL_MS = 5 * 60 * 1000

/** New jobs across the user's alerts, polled; shows a browser notification when the number goes up. */
function useNewJobCount(): number {
  const [count, setCount] = useState(0)
  const last = useRef<number | null>(null)
  useEffect(() => {
    let live = true
    const load = () =>
      api
        .alertsSummary()
        .then((s) => {
          if (!live) return
          const prev = last.current
          last.current = s.newCount
          setCount(s.newCount)
          if (
            prev !== null &&
            s.newCount > prev &&
            document.hidden &&
            'Notification' in window &&
            Notification.permission === 'granted'
          ) {
            new Notification('New jobs for your alerts', {
              body: `${s.newCount - prev} new ${s.newCount - prev === 1 ? 'job matches' : 'jobs match'} your saved searches.`,
            })
          }
        })
        .catch(() => null)
    load()
    const timer = window.setInterval(load, ALERT_POLL_MS)
    window.addEventListener(ALERTS_CHANGED, load)
    return () => {
      live = false
      window.clearInterval(timer)
      window.removeEventListener(ALERTS_CHANGED, load)
    }
  }, [])
  return count
}

const SIDEBAR_KEY = 'jobradar.sidebar.collapsed'

export function Layout({ children }: { children: React.ReactNode }) {
  const width = useLocation().pathname.startsWith('/jobs') ? 'max-w-7xl' : 'max-w-5xl'
  const [offline, setOffline] = useState(false)
  const newJobs = useNewJobCount()
  const { session } = useSession()
  const email = session?.user.email ?? ''
  // the name from the account step, else the one Google gave, else the email
  const [accountName, setAccountName] = useState('')
  useEffect(() => {
    if (!authEnabled || !session) return
    api
      .getAccount()
      .then((a) => setAccountName(a.account?.fullName ?? ''))
      .catch(() => undefined)
  }, [session?.user.id])
  const displayName = accountName || userName(session?.user) || email
  // collapsed = icons only; remembered between visits (small screens start collapsed)
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    const saved = localStorage.getItem(SIDEBAR_KEY)
    return saved === null ? window.innerWidth < 768 : saved === '1'
  })

  useEffect(() => {
    api
      .health()
      .then(() => setOffline(false))
      .catch(() => setOffline(true))
  }, [])

  function toggle() {
    setCollapsed((c) => {
      localStorage.setItem(SIDEBAR_KEY, c ? '0' : '1')
      return !c
    })
  }

  const badge = newJobs > 99 ? '99+' : String(newJobs)

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-slate-200/80 bg-white transition-[width] duration-200 ${
          collapsed ? 'w-[68px]' : 'w-60'
        }`}
        aria-label="Sidebar"
      >
        <div className={`flex h-16 items-center border-b border-slate-100 ${collapsed ? 'justify-center' : 'gap-2.5 px-4'}`}>
          <NavLink to="/" className="flex items-center gap-2.5" title="Job Radar">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
              <Radar className="h-5 w-5" />
            </div>
            {!collapsed && <span className="text-[15px] font-semibold tracking-tight text-slate-900">Job Radar</span>}
          </NavLink>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const showBadge = item.to === '/jobs' && newJobs > 0
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `relative flex items-center rounded-lg py-2.5 text-sm font-medium transition-colors ${
                    collapsed ? 'justify-center px-0' : 'gap-3 px-3'
                  } ${isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'}`
                }
              >
                <Icon className="h-[18px] w-[18px] shrink-0" />
                {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                {showBadge && (
                  <span
                    className={`rounded-full bg-rose-500 px-1.5 text-[11px] font-semibold leading-[18px] text-white ${
                      collapsed ? 'absolute -right-0.5 -top-0.5' : ''
                    }`}
                    title={`${newJobs} new ${newJobs === 1 ? 'job' : 'jobs'} for your alerts`}
                  >
                    {badge}
                  </span>
                )}
              </NavLink>
            )
          })}
        </nav>

        <div className="space-y-2 border-t border-slate-100 p-3">
          {offline && (
            <div
              className={`flex items-center rounded-lg border border-rose-200 bg-rose-50 py-2 text-xs font-medium text-rose-700 ${
                collapsed ? 'justify-center' : 'gap-2 px-3'
              }`}
              title="Server offline"
            >
              <WifiOff className="h-4 w-4 shrink-0" />
              {!collapsed && 'Server offline'}
            </div>
          )}
          {authEnabled && session && (
            <div
              className={`flex items-center rounded-lg py-1.5 ${collapsed ? 'flex-col gap-2' : 'gap-3 px-2'}`}
            >
              <NavLink
                to="/profile"
                className="flex min-w-0 flex-1 items-center gap-3 rounded-lg hover:opacity-90"
                title={email ? `Signed in as ${email}` : 'Your profile'}
              >
                <UserAvatar user={session.user} size={collapsed ? 34 : 36} />
                {!collapsed && (
                  <span className="min-w-0 text-left">
                    <span className="block truncate text-sm font-medium text-slate-800">{displayName}</span>
                    {email && displayName !== email && (
                      <span className="block truncate text-[11px] text-slate-400">{email}</span>
                    )}
                  </span>
                )}
              </NavLink>
              <button
                type="button"
                onClick={() => signOut()}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-800"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="h-[18px] w-[18px]" />
              </button>
            </div>
          )}
          <SettingsMenu collapsed={collapsed} />
          <ThemeButton collapsed={collapsed} />
          <button
            type="button"
            onClick={toggle}
            className={`flex w-full items-center rounded-lg py-2 text-sm text-slate-500 hover:bg-slate-100 hover:text-slate-800 ${
              collapsed ? 'justify-center' : 'gap-3 px-3'
            }`}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <PanelLeftOpen className="h-[18px] w-[18px]" /> : <PanelLeftClose className="h-[18px] w-[18px]" />}
            {!collapsed && 'Collapse'}
          </button>
        </div>
      </aside>

      <div className={`transition-[padding] duration-200 ${collapsed ? 'pl-[68px]' : 'pl-60'}`}>
        <main className={`mx-auto w-full ${width} px-4 py-6 sm:px-6 sm:py-10`}>{children}</main>
      </div>
    </div>
  )
}
