import { UserCheck } from 'lucide-react'
import type { Profile } from '../../types/api'

interface ProfileSwitcherProps {
  profiles: Profile[]
  activeProfileId: number | null
  creatingNew: boolean
  onSelect: (profileId: number) => void
}

/** Pills for switching between saved profiles. */
export function ProfileSwitcher({
  profiles,
  activeProfileId,
  creatingNew,
  onSelect,
}: ProfileSwitcherProps) {
  if (profiles.length === 0) return null

  return (
    <div className="flex flex-wrap items-center gap-2">
      {profiles.map((p) => {
        const active = !creatingNew && p.id === activeProfileId
        return (
          <button
            key={p.id}
            type="button"
            onClick={() => onSelect(p.id)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors ${
              active
                ? 'border-slate-900 bg-slate-900 text-white'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <UserCheck className="h-3.5 w-3.5" />
            <span>{p.name}</span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] uppercase ${
                active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
              }`}
            >
              {p.mode.replace('_', ' ')}
            </span>
          </button>
        )
      })}
      {creatingNew && (
        <span className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-800">
          Creating New Profile...
        </span>
      )}
    </div>
  )
}
