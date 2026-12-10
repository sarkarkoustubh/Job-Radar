import { useEffect, useState } from 'react'

const SIZES = {
  xs: 'h-5 w-5 rounded text-[9px]',
  sm: 'h-8 w-8 rounded-lg text-xs',
  md: 'h-10 w-10 rounded-lg text-sm',
  lg: 'h-12 w-12 rounded-xl text-base',
} as const

const RETRIES = 1
const RETRY_MS = 6000

const initials = (name: string) => (name || '?').replace(/[^A-Za-z0-9 ]/g, '').slice(0, 2).toUpperCase() || '?'

/**
 * The company's real logo; its initials while the logo loads and when there is none, so a box is never empty.
 * The logo sits on a white tile in both light and dark mode (`logo-tile`), because most logos are drawn for a
 * white background.
 */
export function CompanyLogo({
  name,
  logoUrl,
  size = 'md',
}: {
  name: string
  logoUrl?: string | null
  size?: keyof typeof SIZES
}) {
  const [state, setState] = useState<'loading' | 'shown' | 'failed'>(logoUrl ? 'loading' : 'failed')
  // a logo the server has not downloaded yet is fetched in the background: ask once more a little later
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    setState(logoUrl ? 'loading' : 'failed')
    setAttempt(0)
  }, [logoUrl])
  useEffect(() => {
    if (state !== 'failed' || !logoUrl || attempt >= RETRIES) return
    const t = window.setTimeout(() => {
      setAttempt((a) => a + 1)
      setState('loading')
    }, RETRY_MS)
    return () => window.clearTimeout(t)
  }, [state, logoUrl, attempt])
  const src = logoUrl && attempt > 0 ? `${logoUrl}${logoUrl.includes('?') ? '&' : '?'}try=${attempt}` : logoUrl

  const box = `${SIZES[size]} relative flex shrink-0 items-center justify-center overflow-hidden`
  const shown = state === 'shown'
  return (
    <span className={`${box} ${shown ? 'logo-tile border border-slate-200 bg-white p-0.5' : 'bg-slate-100 font-semibold text-slate-600'}`}>
      {!shown && <span aria-hidden="true">{initials(name)}</span>}
      {logoUrl && state !== 'failed' && (
        <img
          src={src ?? undefined}
          alt=""
          loading="lazy"
          decoding="async"
          className={`h-full w-full object-contain ${shown ? '' : 'absolute inset-0 opacity-0'}`}
          onLoad={(e) => setState(e.currentTarget.naturalWidth > 1 ? 'shown' : 'failed')}
          onError={() => setState('failed')}
        />
      )}
    </span>
  )
}
