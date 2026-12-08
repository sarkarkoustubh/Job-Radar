import type { InputHTMLAttributes, ReactNode } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import type { OptionSource } from '../../data/profileOptions'
import type { ManualProfile } from '../../types/manualProfile'
import type { Errors } from '../../utils/manualProfile'

export interface StepProps {
  m: ManualProfile
  update: (fn: (m: ManualProfile) => ManualProfile) => void
  errors: Errors
}

/** Replace one entry (by id) in a list field. */
export function patchItem<T extends { id: string }>(list: T[], id: string, patch: Partial<T>): T[] {
  return list.map((x) => (x.id === id ? { ...x, ...patch } : x))
}

export function Field({ label, required, error, hint, className = '', children }: {
  label: string
  required?: boolean
  error?: string
  hint?: string
  className?: string
  children: ReactNode
}) {
  return (
    <div className={className}>
      <span className="label-text">
        {label}
        {required ? <span className="ml-0.5 text-rose-500">*</span> : <span className="ml-1 font-normal text-slate-400">(optional)</span>}
      </span>
      {children}
      {error ? <p className="mt-1 text-xs text-rose-600">{error}</p> : hint ? <p className="mt-1 text-xs text-slate-400">{hint}</p> : null}
    </div>
  )
}

export function TextInput({ value, onChange, invalid, ...rest }: {
  value: string
  onChange: (v: string) => void
  invalid?: boolean
} & Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange'>) {
  return (
    <input
      {...rest}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={`input-field ${invalid ? 'border-rose-400' : ''} ${rest.className ?? ''}`}
    />
  )
}

export function Section({ title, description, children, action }: { title: string; description?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="card p-5 space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">{title}</h2>
          {description && <p className="mt-0.5 text-sm text-slate-500">{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  )
}

export function EntryCard({ title, onRemove, children }: { title: string; onRemove?: () => void; children: ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
        {onRemove && (
          <button type="button" onClick={onRemove} className="btn-ghost py-1 text-rose-600 hover:bg-rose-50 hover:text-rose-700">
            <Trash2 className="h-4 w-4" /> Remove
          </button>
        )}
      </div>
      {children}
    </div>
  )
}

export function AddButton({ label, onClick, disabled }: { label: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} className="btn-secondary">
      <Plus className="h-4 w-4" /> {label}
    </button>
  )
}

export const Grid = ({ children }: { children: ReactNode }) => <div className="grid gap-4 sm:grid-cols-2">{children}</div>

export function Checkbox({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <label className="inline-flex items-center gap-2 text-sm text-slate-700">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500" />
      {label}
    </label>
  )
}

/** Years from this year back to 1960 (plus a few future years when `future` is set, for ongoing courses). */
export function yearOptions(future = 0): OptionSource {
  const now = new Date().getFullYear()
  const years: string[] = []
  for (let y = now + future; y >= 1960; y--) years.push(String(y))
  return [{ group: '', options: years.map((label) => ({ label })) }]
}

export const ErrorBanner = ({ message }: { message?: string }) =>
  message ? <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{message}</p> : null
