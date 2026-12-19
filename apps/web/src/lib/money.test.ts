import { describe, expect, it } from 'vitest'
import { formatMoney, FALLBACK_CURRENCY } from './money'

const norm = (s: string) => s.replace(/\u00a0|\u202f/g, ' ')

describe('formatMoney', () => {
  it('formats in the given currency and locale', () => {
    expect(norm(formatMoney(12.5, 'EUR', 'es'))).toBe('12,50 €')
    expect(formatMoney(12.5, 'USD', 'en')).toBe('$12.50')
  })

  it('accepts decimal strings from the API', () => {
    expect(formatMoney('7.00', 'GBP', 'en')).toBe('£7.00')
  })

  it('falls back to the default currency when none is set', () => {
    expect(FALLBACK_CURRENCY).toBe('EUR')
    expect(formatMoney(3, undefined, 'en')).toBe('€3.00')
    expect(formatMoney(3, null, 'en')).toBe('€3.00')
  })

  it('uses Western digits for Arabic', () => {
    expect(formatMoney(5, 'AED', 'ar')).toMatch(/5\.00/)
  })

  it('treats bad input as zero and survives unknown currency codes', () => {
    expect(formatMoney('abc', 'USD', 'en')).toBe('$0.00')
    expect(formatMoney(2, 'NOTACODE', 'en')).toBe('2.00 NOTACODE')
  })
})
