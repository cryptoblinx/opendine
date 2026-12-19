import { describe, expect, it } from 'vitest'

import { assignmentSourceLabelKey, shouldAutoAssign } from './autoAssign'

const base = {
  available: true,
  service: 'dinner' as const,
  assignedCount: 0,
  alreadyTried: false,
}

describe('shouldAutoAssign', () => {
  it('asks the app to split an empty lunch or dinner once', () => {
    expect(shouldAutoAssign(base)).toBe(true)
    expect(shouldAutoAssign({ ...base, service: 'lunch' })).toBe(true)
  })

  it('does not when the restaurant cannot use it', () => {
    expect(shouldAutoAssign({ ...base, available: false })).toBe(false)
  })

  it('does not for the whole-day view', () => {
    expect(shouldAutoAssign({ ...base, service: 'all' })).toBe(false)
  })

  it('does not when a table already has a waiter', () => {
    expect(shouldAutoAssign({ ...base, assignedCount: 1 })).toBe(false)
  })

  it('does not ask twice for the same date and service', () => {
    expect(shouldAutoAssign({ ...base, alreadyTried: true })).toBe(false)
  })
})

describe('assignmentSourceLabelKey', () => {
  it('labels who set the waiter only where the app can split', () => {
    expect(assignmentSourceLabelKey('auto', true)).toBe('assignmentSourceAuto')
    expect(assignmentSourceLabelKey('manual', true)).toBe('assignmentSourceManual')
  })

  it('shows nothing new to restaurants without the feature', () => {
    expect(assignmentSourceLabelKey('manual', false)).toBeNull()
    expect(assignmentSourceLabelKey(null, true)).toBeNull()
  })
})
