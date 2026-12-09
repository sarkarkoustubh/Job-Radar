import { useEffect, useState } from 'react'
import type { User } from '@supabase/supabase-js'

/** The picture and name the sign-in provider gave us (Google sends both; email sign-ups have neither). */
export function userPicture(user: User | null | undefined): string {
  const meta = (user?.user_metadata ?? {}) as Record<string, unknown>
  const url = meta.avatar_url ?? meta.picture
  return typeof url === 'string' ? url : ''
}

export function userName(user: User | null | undefined): string {
  const meta = (user?.user_metadata ?? {}) as Record<string, unknown>
  const name = meta.full_name ?? meta.name
  return typeof name === 'string' && name.trim() ? name.trim() : ''
}

function initials(name: string, email: string): string {
  const words = name.split(/\s+/).filter(Boolean)
  if (words.length >= 2) return (words[0][0] + words[words.length - 1][0]).toUpperCase()
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (email[0] ?? '?').toUpperCase()
}

// one calm colour per person, picked from the email so it stays the same between visits
const COLOURS = ['bg-sky-600', 'bg-emerald-600', 'bg-violet-600', 'bg-amber-600', 'bg-rose-600', 'bg-teal-600', 'bg-indigo-600']

function colourFor(key: string): string {
  let h = 0
  for (const ch of key) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return COLOURS[h % COLOURS.length]
}

/** Round profile picture; falls back to the person's initials when there is no picture or it fails to load. */
export function UserAvatar({ user, size = 32 }: { user: User | null | undefined; size?: number }) {
  const picture = userPicture(user)
  const name = userName(user)
  const email = user?.email ?? ''
  const [broken, setBroken] = useState(false)
  useEffect(() => setBroken(false), [picture])

  const style = { width: size, height: size, fontSize: Math.round(size * 0.4) }
  if (picture && !broken) {
    return (
      <img
        src={picture}
        alt={name || email || 'Your profile picture'}
        style={style}
        className="shrink-0 rounded-full object-cover ring-2 ring-white shadow-sm"
        referrerPolicy="no-referrer"
        onError={() => setBroken(true)}
      />
    )
  }
  return (
    <span
      style={style}
      className={`flex shrink-0 items-center justify-center rounded-full font-semibold text-white ring-2 ring-white shadow-sm ${colourFor(email || name)}`}
      aria-label={name || email || 'Your profile'}
      role="img"
    >
      {initials(name, email)}
    </span>
  )
}
