import { useSyncExternalStore } from 'react'

/** Light or dark look, remembered in this browser; the first visit follows the device's own setting. */
export type Theme = 'light' | 'dark'

const KEY = 'jobradar.theme'
const listeners = new Set<() => void>()

function initial(): Theme {
  try {
    const saved = localStorage.getItem(KEY)
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    /* storage can be blocked */
  }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

let current: Theme = initial()

function apply(t: Theme) {
  document.documentElement.classList.toggle('dark', t === 'dark')
  document.documentElement.style.colorScheme = t // native controls (scrollbars, date pickers) follow too
}
apply(current)

export function setTheme(t: Theme) {
  current = t
  apply(t)
  try {
    localStorage.setItem(KEY, t)
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l())
}

export function useTheme(): [Theme, (t: Theme) => void] {
  const t = useSyncExternalStore(
    (l) => (listeners.add(l), () => listeners.delete(l)),
    () => current,
  )
  return [t, setTheme]
}
