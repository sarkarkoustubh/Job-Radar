import { useState } from 'react'

const SIZES = {
  xs: 'h-5 w-5 rounded text-[9px]',
  sm: 'h-8 w-8 rounded-lg text-xs',
  md: 'h-10 w-10 rounded-lg text-sm',
  lg: 'h-12 w-12 rounded-xl text-base',
} as const

/** The company's real logo; its initials when there is no logo. */
export function CompanyLogo({
  name,
  logoUrl,
  size = 'md',
}: {
  name: string
  logoUrl?: string | null
  size?: keyof typeof SIZES
}) {
  const [failed, setFailed] = useState(false)
  const box = `${SIZES[size]} flex shrink-0 items-center justify-center overflow-hidden`
  if (logoUrl && !failed) {
    return (
      <span className={`${box} border border-slate-200 bg-white p-0.5`}>
        <img
          src={logoUrl}
          alt=""
          loading="lazy"
          className="h-full w-full object-contain"
          onError={() => setFailed(true)}
        />
      </span>
    )
  }
  return (
    <span className={`${box} bg-slate-100 font-semibold text-slate-600`} aria-hidden="true">
      {(name || '?').replace(/[^A-Za-z0-9 ]/g, '').slice(0, 2).toUpperCase() || '?'}
    </span>
  )
}
