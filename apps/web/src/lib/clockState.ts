/** The fields of a shift the clock needs, as the timesheet returns them. */
export interface ShiftLike {
  actual_clock_in_at?: string | null
  actual_clock_out_at?: string | null
}

/** The fields of a clock event the clock needs. */
export interface ClockEventLike {
  event_type: 'clock_in' | 'clock_out' | 'break_start' | 'break_end'
  occurred_at: string
}

export type ClockState =
  | { kind: 'off' }
  | { kind: 'working'; since: string }
  | { kind: 'onBreak'; since: string }

/**
 * Where a worker stands now: off, working, or on a break, and since when.
 *
 * Only the open shift (clocked in, not out) counts, and only break events from
 * after its clock-in, so a break left open in an earlier shift is not carried
 * into this one.
 */
export function clockState(shifts: ShiftLike[], events: ClockEventLike[]): ClockState {
  const open = shifts.find(s => s.actual_clock_in_at && !s.actual_clock_out_at)
  if (!open?.actual_clock_in_at) return { kind: 'off' }

  const clockedIn = Date.parse(open.actual_clock_in_at)
  const breaks = events
    .filter(
      e =>
        (e.event_type === 'break_start' || e.event_type === 'break_end') &&
        Date.parse(e.occurred_at) >= clockedIn,
    )
    .sort((a, b) => Date.parse(a.occurred_at) - Date.parse(b.occurred_at))
  const last = breaks[breaks.length - 1]

  if (last?.event_type === 'break_start') return { kind: 'onBreak', since: last.occurred_at }
  return { kind: 'working', since: open.actual_clock_in_at }
}
