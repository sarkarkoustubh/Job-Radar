import { useEffect, useMemo, useRef, useState } from 'react'
import { Check, ChevronDown, PenLine, Search, X } from 'lucide-react'
import type { Option, OptionSource } from '../../data/profileOptions'
import { OTHER, type Choice, type Pick } from '../../types/manualProfile'
import { choiceText } from '../../utils/manualProfile'

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

function matches(opt: Option, group: string, words: string[]): boolean {
  if (!words.length) return true
  const hay = norm([opt.label, group, ...(opt.aliases ?? [])].join(' '))
  const compact = hay.replace(/ /g, '')
  return words.every((w) => hay.includes(w) || compact.includes(w))
}

interface PopoverProps {
  source: OptionSource
  selected: (label: string) => boolean
  onPick: (label: string) => void
  onOther: (text: string) => void
  allowOther: boolean
  otherInitial: string
  onClose: () => void
  multi: boolean
}

function Popover({ source, selected, onPick, onOther, allowOther, otherInitial, onClose, multi }: PopoverProps) {
  const [query, setQuery] = useState('')
  const [otherMode, setOtherMode] = useState(false)
  const [otherText, setOtherText] = useState(otherInitial)
  const searchRef = useRef<HTMLInputElement>(null)
  const otherRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    ;(otherMode ? otherRef : searchRef).current?.focus()
  }, [otherMode])

  const words = norm(query).split(' ').filter(Boolean)
  const filtered = useMemo(
    () =>
      source
        .map((g) => ({ group: g.group, options: g.options.filter((o) => matches(o, g.group, words)) }))
        .filter((g) => g.options.length),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [source, query],
  )
  const total = filtered.reduce((n, g) => n + g.options.length, 0)
  const first = filtered[0]?.options[0]

  const startOther = () => {
    setOtherText(query.trim() || otherInitial)
    setOtherMode(true)
  }
  const submitOther = () => {
    const t = otherText.trim()
    if (!t) return
    onOther(t)
    setOtherText('')
    setOtherMode(false)
    setQuery('')
    if (!multi) onClose()
  }

  if (otherMode) {
    return (
      <div className="p-3 space-y-2">
        <p className="text-xs font-medium text-slate-600">Type your own value</p>
        <input
          ref={otherRef}
          className="input-field"
          value={otherText}
          maxLength={150}
          onChange={(e) => setOtherText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              submitOther()
            } else if (e.key === 'Escape') {
              e.stopPropagation()
              setOtherMode(false)
            }
          }}
        />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-ghost py-1.5" onClick={() => setOtherMode(false)}>
            Back to list
          </button>
          <button type="button" className="btn-accent py-1.5" disabled={!otherText.trim()} onClick={submitOther}>
            {multi ? 'Add' : 'Use this'}
          </button>
        </div>
      </div>
    )
  }

  return (
    <>
      <div className="flex items-center gap-2 border-b border-slate-100 px-3 py-2">
        <Search className="h-4 w-4 text-slate-400" />
        <input
          ref={searchRef}
          className="w-full bg-transparent text-sm outline-none placeholder:text-slate-400"
          placeholder="Search…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              if (first) {
                onPick(first.label)
                setQuery('')
              } else if (allowOther && query.trim()) startOther()
            }
          }}
        />
        {query && (
          <button type="button" onClick={() => setQuery('')} className="text-slate-400 hover:text-slate-600" aria-label="Clear search">
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="max-h-72 overflow-y-auto py-1" role="listbox">
        {filtered.map((g, gi) => (
          <div key={`${g.group}-${gi}`}>
            {g.group && (
              <div className="sticky top-0 bg-slate-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                {g.group}
              </div>
            )}
            {g.options.map((o) => {
              const on = selected(o.label)
              return (
                <button
                  key={o.label}
                  type="button"
                  role="option"
                  aria-selected={on}
                  onClick={() => {
                    onPick(o.label)
                    setQuery('')
                  }}
                  className={`flex w-full items-start gap-2 px-3 py-1.5 text-left text-sm hover:bg-indigo-50 ${on ? 'text-indigo-700 font-medium' : 'text-slate-700'}`}
                >
                  <Check className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${on ? 'opacity-100' : 'opacity-0'}`} />
                  <span>
                    {o.label}
                    {o.hint && <span className="block text-xs font-normal text-slate-400">{o.hint}</span>}
                  </span>
                </button>
              )
            })}
          </div>
        ))}
        {total === 0 && <p className="px-3 py-3 text-sm text-slate-500">No match for “{query}”.</p>}
      </div>
      {allowOther && (
        <button
          type="button"
          onClick={startOther}
          className="flex w-full items-center gap-2 border-t border-slate-100 px-3 py-2 text-left text-sm font-medium text-indigo-700 hover:bg-indigo-50"
        >
          <PenLine className="h-4 w-4" />
          {query.trim() ? `Other: use “${query.trim()}”` : 'Other (please specify)'}
        </button>
      )}
    </>
  )
}

function useDismiss(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) close()
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, close])
  return ref
}

const triggerCls = (invalid: boolean, disabled: boolean) =>
  `input-field flex min-h-[38px] items-center justify-between gap-2 text-left ${invalid ? 'border-rose-400' : ''} ${disabled ? 'bg-slate-50 text-slate-400 cursor-not-allowed' : ''}`

interface SelectProps {
  source: OptionSource
  value: Pick
  onChange: (v: Pick) => void
  placeholder?: string
  allowOther?: boolean
  disabled?: boolean
  invalid?: boolean
  clearable?: boolean
}

/** Single-choice pop-up with search and an "Other (please specify)" entry. */
export function Select({ source, value, onChange, placeholder = 'Select…', allowOther = true, disabled = false, invalid = false, clearable = true }: SelectProps) {
  const [open, setOpen] = useState(false)
  const close = useMemo(() => () => setOpen(false), [])
  const ref = useDismiss(open, close)
  const text = choiceText(value)

  return (
    <div ref={ref} className="relative">
      <button type="button" disabled={disabled} onClick={() => setOpen((o) => !o)} className={triggerCls(invalid, disabled)} aria-haspopup="listbox" aria-expanded={open}>
        <span className={`truncate ${text ? '' : 'text-slate-400'}`}>
          {text ? (value?.value === OTHER ? `Other: ${text}` : text) : placeholder}
        </span>
        <span className="flex items-center gap-1">
          {clearable && value && !disabled && (
            <span
              role="button"
              tabIndex={-1}
              aria-label="Clear"
              onClick={(e) => {
                e.stopPropagation()
                onChange(null)
              }}
              className="text-slate-400 hover:text-rose-500"
            >
              <X className="h-3.5 w-3.5" />
            </span>
          )}
          <ChevronDown className="h-4 w-4 text-slate-400" />
        </span>
      </button>
      {open && (
        <div className="absolute z-30 mt-1 w-full min-w-[16rem] overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
          <Popover
            source={source}
            multi={false}
            allowOther={allowOther}
            otherInitial={value?.value === OTHER ? value.otherText ?? '' : ''}
            selected={(l) => value?.value === l}
            onPick={(l) => {
              onChange({ value: l })
              setOpen(false)
            }}
            onOther={(t) => onChange({ value: OTHER, otherText: t })}
            onClose={close}
          />
        </div>
      )}
    </div>
  )
}

interface MultiSelectProps {
  source: OptionSource
  value: Choice[]
  onChange: (v: Choice[]) => void
  placeholder?: string
  allowOther?: boolean
  invalid?: boolean
  max?: number
  /** Selecting this label clears the others, and selecting another clears it (e.g. "All India"). */
  exclusive?: string
}

/** Multi-choice pop-up with search, chips and "Other" entries. */
export function MultiSelect({ source, value, onChange, placeholder = 'Select…', allowOther = true, invalid = false, max, exclusive }: MultiSelectProps) {
  const [open, setOpen] = useState(false)
  const close = useMemo(() => () => setOpen(false), [])
  const ref = useDismiss(open, close)
  const full = max !== undefined && value.length >= max

  const toggle = (label: string) => {
    if (value.some((c) => c.value === label)) return onChange(value.filter((c) => c.value !== label))
    if (exclusive && label === exclusive) return onChange([{ value: label }])
    const rest = exclusive ? value.filter((c) => c.value !== exclusive) : value
    if (max !== undefined && rest.length >= max) return
    onChange([...rest, { value: label }])
  }
  const addOther = (t: string) => {
    if (value.some((c) => choiceText(c).toLowerCase() === t.toLowerCase())) return
    if (full) return
    const rest = exclusive ? value.filter((c) => c.value !== exclusive) : value
    onChange([...rest, { value: OTHER, otherText: t }])
  }

  return (
    <div ref={ref} className="relative">
      <div
        role="button"
        tabIndex={0}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            setOpen((o) => !o)
          }
        }}
        className={`${triggerCls(invalid, false)} cursor-pointer flex-wrap`}
        aria-haspopup="listbox"
        aria-expanded={open}
      >
        <span className="flex flex-1 flex-wrap gap-1.5">
          {value.length === 0 && <span className="text-slate-400">{placeholder}</span>}
          {value.map((c, i) => (
            <span key={`${c.value}-${c.otherText ?? ''}-${i}`} className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
              {choiceText(c)}
              <button
                type="button"
                aria-label={`Remove ${choiceText(c)}`}
                onClick={(e) => {
                  e.stopPropagation()
                  onChange(value.filter((_, j) => j !== i))
                }}
                className="hover:text-rose-600"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </span>
        <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
      </div>
      {open && (
        <div className="absolute z-30 mt-1 w-full min-w-[16rem] overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
          {full && <p className="bg-amber-50 px-3 py-1.5 text-xs text-amber-800">You can choose up to {max}. Remove one to add another.</p>}
          <Popover
            source={source}
            multi
            allowOther={allowOther}
            otherInitial=""
            selected={(l) => value.some((c) => c.value === l)}
            onPick={toggle}
            onOther={addOther}
            onClose={close}
          />
        </div>
      )}
    </div>
  )
}
