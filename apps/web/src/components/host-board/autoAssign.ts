import type { HostService } from './types'

export interface AutoAssignCheck {
  available: boolean
  service: HostService
  assignedCount: number
  alreadyTried: boolean
}

/**
 * Should the board ask the app to split the tables among the waiters on shift?
 * Only for lunch or dinner (a split is per service), only when no table has a
 * waiter yet, and once per date and service while the page is open.
 */
export function shouldAutoAssign({
  available,
  service,
  assignedCount,
  alreadyTried,
}: AutoAssignCheck): boolean {
  return available && service !== 'all' && assignedCount === 0 && !alreadyTried
}

export type AssignmentSourceKey = 'assignmentSourceAuto' | 'assignmentSourceManual'

/** Who set a table's waiter, shown only where the app can split (else nothing new). */
export function assignmentSourceLabelKey(
  source: 'auto' | 'manual' | null | undefined,
  autoAssignAvailable: boolean
): AssignmentSourceKey | null {
  if (!autoAssignAvailable || !source) return null
  return source === 'auto' ? 'assignmentSourceAuto' : 'assignmentSourceManual'
}

export interface AutoAssignResult {
  method: 'ai' | 'rule' | 'none'
  reason: 'already_assigned' | 'no_servers_on_shift' | 'service_closed' | 'past_date' | null
  assignments: { staff_id: string }[]
}
