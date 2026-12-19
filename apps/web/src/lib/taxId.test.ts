import { describe, expect, it } from 'vitest'
import { isBlankTaxId, normalizeTaxId } from './taxId'

describe('normalizeTaxId', () => {
  it('strips spaces, dots, dashes and slashes and upper-cases the rest', () => {
    expect(normalizeTaxId(' b-12.345 674 ')).toBe('B12345674')
    expect(normalizeTaxId('12/345/6789')).toBe('123456789')
  })

  it('accepts 2 to 20 letters or digits', () => {
    expect(normalizeTaxId('A1')).toBe('A1')
    expect(normalizeTaxId('X'.repeat(20))).toBe('X'.repeat(20))
  })

  it('refuses ids that are too short, too long or carry other characters', () => {
    expect(normalizeTaxId('A')).toBeNull()
    expect(normalizeTaxId('X'.repeat(21))).toBeNull()
    expect(normalizeTaxId('AB#12')).toBeNull()
    expect(normalizeTaxId('x'.repeat(100))).toBeNull()
  })
})

describe('isBlankTaxId', () => {
  it('treats separators alone as blank', () => {
    expect(isBlankTaxId('')).toBe(true)
    expect(isBlankTaxId(' - . ')).toBe(true)
    expect(isBlankTaxId('B1')).toBe(false)
  })
})
