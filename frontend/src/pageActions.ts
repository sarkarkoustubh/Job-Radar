import { useSyncExternalStore } from 'react'

/**
 * Actions a page offers to the sidebar's Settings menu. The Find jobs page registers "Get alerts for this
 * search" while it shows results; other pages register nothing, and the menu explains why it is unavailable.
 */
export interface AlertAction {
  /** Why it cannot be used right now (no search yet, already viewing an alert); null when it can. */
  unavailable: string | null
  run: () => void
}

let alertAction: AlertAction | null = null
const listeners = new Set<() => void>()

export function setAlertAction(a: AlertAction | null) {
  alertAction = a
  listeners.forEach((l) => l())
}

export function useAlertAction(): AlertAction | null {
  return useSyncExternalStore(
    (l) => (listeners.add(l), () => listeners.delete(l)),
    () => alertAction,
  )
}
