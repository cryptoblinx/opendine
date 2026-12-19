import { describe, expect, it } from 'vitest'
import { clockState, type ClockEventLike } from './clockState'

/**
 * A worker's own clock page shows one of three states, and so which buttons
 * they get: clock in; start a break or clock out; end the break.
 */
const CLOCKED_IN = '2026-09-26T08:00:00Z'
const OPEN = { actual_clock_in_at: CLOCKED_IN, actual_clock_out_at: null }

function event(event_type: ClockEventLike['event_type'], occurred_at: string): ClockEventLike {
  return { event_type, occurred_at }
}

describe('clockState', () => {
  it('is off when no shift is open', () => {
    const done = { actual_clock_in_at: CLOCKED_IN, actual_clock_out_at: '2026-09-26T16:00:00Z' }

    expect(clockState([done], [])).toEqual({ kind: 'off' })
    expect(clockState([], [])).toEqual({ kind: 'off' })
  })

  it('is off for a scheduled shift nobody has clocked into', () => {
    expect(clockState([{ actual_clock_in_at: null, actual_clock_out_at: null }], [])).toEqual({
      kind: 'off',
    })
  })

  it('is working since the open shift was clocked into', () => {
    expect(clockState([OPEN], [])).toEqual({ kind: 'working', since: CLOCKED_IN })
  })

  it('is on a break after a break starts and has not ended', () => {
    const started = '2026-09-26T11:00:00Z'

    expect(clockState([OPEN], [event('break_start', started)])).toEqual({
      kind: 'onBreak',
      since: started,
    })
  })

  it('is working again once the break ends, whatever order the events arrive in', () => {
    const events = [
      event('break_end', '2026-09-26T11:30:00Z'),
      event('break_start', '2026-09-26T11:00:00Z'),
    ]

    expect(clockState([OPEN], events)).toEqual({ kind: 'working', since: CLOCKED_IN })
  })

  it('ignores a break left open in an earlier shift', () => {
    const yesterday = event('break_start', '2026-09-25T11:00:00Z')

    expect(clockState([OPEN], [yesterday])).toEqual({ kind: 'working', since: CLOCKED_IN })
  })
})
