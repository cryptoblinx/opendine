import { describe, expect, it } from 'vitest'
import { dinerZoneOptions } from './dinerZones'

describe('dinerZoneOptions', () => {
  it('offers nothing when the restaurant does not let diners choose', () => {
    expect(dinerZoneOptions({ diner_zone_choice: false, diner_zones: ['terrace'] })).toEqual([])
    expect(dinerZoneOptions(undefined)).toEqual([])
  })

  it('offers the restaurant zones when it does', () => {
    expect(dinerZoneOptions({ diner_zone_choice: true, diner_zones: ['indoor', 'terrace'] })).toEqual([
      'indoor',
      'terrace',
    ])
  })

  it('drops a zone the page has no label for', () => {
    expect(dinerZoneOptions({ diner_zone_choice: true, diner_zones: ['terrace', 'roof'] })).toEqual(['terrace'])
  })
})
