// Small building blocks for the profile form.
import React from 'react'
import { AlertTriangle, Plus, Trash2 } from 'lucide-react'

export function Section({
  step,
  title,
  description,
  children,
  action,
}: {
  step: number
  title: string
  description?: string
  children: React.ReactNode
  action?: React.ReactNode
}) {
  return (
    <section className="card p-5 sm:p-6">
      <div className="mb-5 flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
            {step}
          </span>
          <div>
            <h2 className="text-base font-semibold text-slate-900">{title}</h2>
            {description && <p className="mt-0.5 text-sm text-slate-500">{description}</p>}
          </div>
        </div>
        {action}
      </div>
      {children}
    </section>
  )
}

/** Amber "check this" marker for values read from the resume with medium/low confidence. */
export function VerifyMark({ show }: { show: boolean }) {
  if (!show) return null
  return (
    <span
      className="ml-1.5 inline-flex items-center gap-0.5 rounded bg-amber-50 px-1 py-px text-[10px] font-medium text-amber-700 ring-1 ring-amber-200"
      title="Read from your resume: please check this value"
    >
      <AlertTriangle className="h-2.5 w-2.5" />
      Check
    </span>
  )
}

export function Field({
  label,
  required,
  verify,
  hint,
  className = '',
  children,
}: {
  label: string
  required?: boolean
  verify?: boolean
  hint?: string
  className?: string
  children: React.ReactNode
}) {
  return (
    <label className={`block ${className}`}>
      <span className="label-text flex items-center">
        {label}
        {required && <span className="ml-0.5 text-rose-500">*</span>}
        <VerifyMark show={Boolean(verify)} />
      </span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-slate-400">{hint}</span>}
    </label>
  )
}

export function TextInput({
  value,
  onChange,
  placeholder,
  type = 'text',
  maxLength,
  inputMode,
}: {
  value: string | number | null | undefined
  onChange: (v: string) => void
  placeholder?: string
  type?: string
  maxLength?: number
  inputMode?: React.HTMLAttributes<HTMLInputElement>['inputMode']
}) {
  return (
    <input
      className="input-field"
      type={type}
      value={value ?? ''}
      placeholder={placeholder}
      maxLength={maxLength}
      inputMode={inputMode}
      onChange={(e) => onChange(e.target.value)}
    />
  )
}

export function Select({
  value,
  onChange,
  options,
  placeholder = 'Select…',
}: {
  value: string | null | undefined
  onChange: (v: string | null) => void
  options: readonly string[]
  placeholder?: string
}) {
  const known = value == null || value === '' || options.includes(value)
  return (
    <select className="input-field" value={value ?? ''} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{placeholder}</option>
      {!known && <option value={value!}>{value}</option>}
      {options.map((o) => (
        <option key={o} value={o}>
          {o}
        </option>
      ))}
    </select>
  )
}

export function YesNo({
  value,
  onChange,
  name,
}: {
  value: boolean | null | undefined
  onChange: (v: boolean | null) => void
  name: string
}) {
  return (
    <div className="flex items-center gap-4 pt-1.5">
      {[
        ['Yes', true],
        ['No', false],
      ].map(([label, v]) => (
        <label key={String(label)} className="inline-flex items-center gap-1.5 text-sm text-slate-700">
          <input
            type="radio"
            name={name}
            checked={value === v}
            onChange={() => onChange(v as boolean)}
            className="h-4 w-4 accent-indigo-600"
          />
          {label as string}
        </label>
      ))}
    </div>
  )
}

export function RemoveButton({ onClick, label }: { onClick: () => void; label: string }) {
  return (
    <button type="button" onClick={onClick} className="btn-ghost px-2 py-1 text-rose-600 hover:bg-rose-50 hover:text-rose-700" title={label}>
      <Trash2 className="h-4 w-4" />
      <span className="sr-only">{label}</span>
    </button>
  )
}

export function AddButton({ onClick, label, disabled }: { onClick: () => void; label: string; disabled?: boolean }) {
  return (
    <button type="button" onClick={onClick} className="btn-secondary" disabled={disabled}>
      <Plus className="h-4 w-4" />
      {label}
    </button>
  )
}

/** One item per line (publications, awards, ...). */
export function LinesInput({
  value,
  onChange,
  placeholder,
  rows = 3,
}: {
  value: string[]
  onChange: (v: string[]) => void
  placeholder?: string
  rows?: number
}) {
  return (
    <textarea
      className="input-field"
      rows={rows}
      value={value.join('\n')}
      placeholder={placeholder}
      onChange={(e) => onChange(e.target.value.split('\n'))}
      onBlur={(e) => onChange(e.target.value.split('\n').map((s) => s.trim()).filter(Boolean))}
    />
  )
}

export function toInt(v: string): number | null {
  const n = parseInt(v, 10)
  return Number.isFinite(n) ? n : null
}

export function toFloat(v: string): number | null {
  const n = parseFloat(v)
  return Number.isFinite(n) ? n : null
}
