import { afterEach, describe, expect, it, vi } from 'vitest'
import { today } from './restaurantToday'

afterEach(() => {
  vi.useRealTimers()
})

describe('today in the restaurant time zone', () => {
  it('is already the next day in Tokyo at 20:30 UTC', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-01T20:30:00Z'))
    expect(today('Asia/Tokyo')).toBe('2026-12-02')
  })

  it('is still the previous day in New York at 02:30 UTC', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-11-29T02:30:00Z'))
    expect(today('America/New_York')).toBe('2026-11-28')
  })

  it('follows summer time', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-07-15T22:30:00Z'))
    expect(today('Europe/Berlin')).toBe('2026-07-16')
  })

  it('falls back to the host zone for a missing or invalid zone', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-01T12:00:00Z'))
    const hostDay = today(Intl.DateTimeFormat().resolvedOptions().timeZone)
    expect(today(undefined)).toBe(hostDay)
    expect(today('')).toBe(hostDay)
    expect(today('Not/AZone')).toBe(hostDay)
  })
})
