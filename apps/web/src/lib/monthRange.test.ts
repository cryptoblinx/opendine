import { describe, expect, it } from 'vitest'
import { monthRange } from './monthRange'

describe('monthRange', () => {
  it.each([
    ['2026-09-15', '2026-09-01', '2026-09-30'],
    ['2026-10-01', '2026-10-01', '2026-10-31'],
    ['2026-12-31', '2026-12-01', '2026-12-31'],
    ['2026-02-10', '2026-02-01', '2026-02-28'],
    ['2028-02-03', '2028-02-01', '2028-02-29'],
  ])('gives the whole month around %s', (day, from, to) => {
    expect(monthRange(day)).toEqual({ date_from: from, date_to: to })
  })
})
