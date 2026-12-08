import { FileText, Sliders, Sparkles } from 'lucide-react'
import type { MatchMode } from '../../types/api'

const MODES = [
  {
    value: 'cv_only' as MatchMode,
    title: 'Upload CV (CV Only)',
    desc: 'Drop PDF/DOCX/TXT CV → auto-extract qualifications, exams & experience.',
    icon: FileText,
  },
  {
    value: 'manual_only' as MatchMode,
    title: 'Manual Eligibility Form',
    desc: 'Works completely without a CV — match strictly by fields you fill below.',
    icon: Sliders,
  },
  {
    value: 'hybrid' as MatchMode,
    title: 'Hybrid (CV + Filters)',
    desc: 'Start from your CV, edit any field freely, and layer preference filters.',
    icon: Sparkles,
  },
] as const

interface MatchModeSelectorProps {
  mode: MatchMode
  onChange: (mode: MatchMode) => void
}

/** The three match-mode cards: CV only, manual only, hybrid. */
export function MatchModeSelector({ mode, onChange }: MatchModeSelectorProps) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
      {MODES.map((m) => {
        const Icon = m.icon
        const selected = mode === m.value
        return (
          <button
            key={m.value}
            type="button"
            onClick={() => onChange(m.value)}
            className={`text-left rounded-xl border p-4 transition-all ${
              selected
                ? 'border-indigo-500 bg-indigo-50/50 ring-2 ring-indigo-500/15'
                : 'border-slate-200 bg-white hover:border-slate-300'
            }`}
          >
            <div className="flex items-center justify-between">
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                  selected ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'
                }`}
              >
                <Icon className="h-4 w-4" />
              </div>
              {selected && (
                <span className="text-[11px] font-semibold text-indigo-700 bg-indigo-100 rounded-full px-2 py-0.5">
                  Selected
                </span>
              )}
            </div>
            <div className="mt-3 text-sm font-semibold text-slate-900">{m.title}</div>
            <p className="mt-1 text-xs text-slate-500 leading-relaxed">{m.desc}</p>
          </button>
        )
      })}
    </div>
  )
}
