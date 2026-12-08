/** "Posted today", "Posted 3 days ago", ... from a YYYY-MM-DD date. */
export function postedLabel(date: string | null | undefined): string {
  if (!date) return ''
  const then = new Date(`${date}T00:00:00`)
  if (Number.isNaN(then.getTime())) return ''
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const days = Math.round((today.getTime() - then.getTime()) / 86_400_000)
  if (days <= 0) return 'Posted today'
  if (days === 1) return 'Posted yesterday'
  if (days < 30) return `Posted ${days} days ago`
  if (days < 60) return 'Posted a month ago'
  return `Posted on ${then.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}`
}
