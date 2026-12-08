export function formatDate(value: string | null | undefined): string {
  if (!value) return 'Not specified'
  const parsed = new Date(value)
  if (!Number.isNaN(parsed.getTime()) && /^\d{4}-\d{2}-\d{2}/.test(value)) {
    return parsed.toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    })
  }
  return value
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  return parsed.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatDeadlineMeta(daysLeft: number | null | undefined, lastDate: string | null | undefined): {
  label: string
  tone: 'urgent' | 'soon' | 'open' | 'closed' | 'unknown'
} {
  if (daysLeft === null || daysLeft === undefined) {
    return {
      label: lastDate ? `Last date: ${formatDate(lastDate)}` : 'Last date not listed',
      tone: 'unknown',
    }
  }
  if (daysLeft < 0) {
    return { label: `Closed ${Math.abs(daysLeft)}d ago`, tone: 'closed' }
  }
  if (daysLeft === 0) {
    return { label: 'Closes today', tone: 'urgent' }
  }
  if (daysLeft === 1) {
    return { label: 'Closes tomorrow', tone: 'urgent' }
  }
  if (daysLeft <= 5) {
    return { label: `Closes in ${daysLeft} days`, tone: 'urgent' }
  }
  if (daysLeft <= 14) {
    return { label: `Closes in ${daysLeft} days`, tone: 'soon' }
  }
  return { label: `Closes in ${daysLeft} days`, tone: 'open' }
}

export function splitCommaList(value: string): string[] {
  return value
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

export function isoDateOffset(daysOffset: number): string {
  const d = new Date()
  d.setDate(d.getDate() + daysOffset)
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}
