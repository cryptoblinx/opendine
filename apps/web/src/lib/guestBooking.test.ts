import { describe, expect, it } from 'vitest'

import {
  buildGuestBookingBody,
  guestDoneMessageKey,
  readGuestToken,
  validateGuestForm,
  type GuestForm,
} from './guestBooking'

const validForm: GuestForm = {
  name: 'Ana García',
  phone: '612 345 678',
  email: 'ana@example.com',
  privacyAccepted: true,
}

describe('validateGuestForm', () => {
  it('accepts a complete form', () => {
    expect(validateGuestForm(validForm)).toEqual({})
  })

  it('accepts a form with no email', () => {
    expect(validateGuestForm({ ...validForm, email: '' })).toEqual({})
    expect(validateGuestForm({ ...validForm, email: '   ' })).toEqual({})
  })

  it('counts the name after trimming: 2 is enough, 1 is not', () => {
    expect(validateGuestForm({ ...validForm, name: '  Al  ' })).toEqual({})
    expect(validateGuestForm({ ...validForm, name: ' A ' }).name).toBe('guestErrorName')
    expect(validateGuestForm({ ...validForm, name: '   ' }).name).toBe('guestErrorName')
    expect(validateGuestForm({ ...validForm, name: '' }).name).toBe('guestErrorName')
  })

  it('caps the name at 120 characters', () => {
    expect(validateGuestForm({ ...validForm, name: 'a'.repeat(120) })).toEqual({})
    expect(validateGuestForm({ ...validForm, name: 'a'.repeat(121) }).name).toBe('guestErrorName')
    expect(validateGuestForm({ ...validForm, name: ` ${'a'.repeat(120)} ` })).toEqual({})
  })

  it('rejects a name with a line break', () => {
    expect(validateGuestForm({ ...validForm, name: 'Ana\nGarcía' }).name).toBe('guestErrorName')
    expect(validateGuestForm({ ...validForm, name: 'Ana\rGarcía' }).name).toBe('guestErrorName')
  })

  it('needs a phone that is not blank', () => {
    expect(validateGuestForm({ ...validForm, phone: '' }).phone).toBe('guestErrorPhone')
    expect(validateGuestForm({ ...validForm, phone: '   ' }).phone).toBe('guestErrorPhone')
    expect(validateGuestForm({ ...validForm, phone: '612345678' })).toEqual({})
  })

  it('leaves phone format to the API', () => {
    expect(validateGuestForm({ ...validForm, phone: '+44 7700 900123' })).toEqual({})
  })

  it('rejects an email that is not well formed', () => {
    for (const email of ['ana', 'ana@', '@example.com', 'ana@example', 'ana @example.com', 'a@b@c.com']) {
      expect(validateGuestForm({ ...validForm, email }).email, email).toBe('guestErrorEmail')
    }
  })

  it('accepts an email with surrounding spaces', () => {
    expect(validateGuestForm({ ...validForm, email: '  ana@example.com ' })).toEqual({})
  })

  it('needs the privacy box ticked', () => {
    expect(validateGuestForm({ ...validForm, privacyAccepted: false }).privacy).toBe('guestErrorPrivacy')
  })

  it('reports every problem at once', () => {
    expect(validateGuestForm({ name: '', phone: '', email: 'x', privacyAccepted: false })).toEqual({
      name: 'guestErrorName',
      phone: 'guestErrorPhone',
      email: 'guestErrorEmail',
      privacy: 'guestErrorPrivacy',
    })
  })
})

describe('buildGuestBookingBody', () => {
  const base = {
    restaurantId: 'r1',
    partySize: 4,
    date: '2026-11-20',
    time: '21:00',
    notes: '',
    form: validForm,
    locale: 'es',
  }

  it('sends the zone only when the diner chose one', () => {
    expect(buildGuestBookingBody({ ...base, zone: 'terrace' }).zone).toBe('terrace')
    expect('zone' in buildGuestBookingBody({ ...base, zone: null })).toBe(false)
  })

  it('builds the contract body', () => {
    expect(buildGuestBookingBody(base)).toEqual({
      restaurant_id: 'r1',
      party_size: 4,
      reservation_date: '2026-11-20',
      reservation_start: '21:00',
      special_requests: null,
      guest_name: 'Ana García',
      guest_phone: '612 345 678',
      guest_email: 'ana@example.com',
      privacy_accepted: true,
      locale: 'es',
    })
  })

  it('trims name, phone, email and notes', () => {
    const body = buildGuestBookingBody({
      ...base,
      notes: '  sin gluten  ',
      form: { name: '  Ana  ', phone: ' 612345678 ', email: ' ana@example.com ', privacyAccepted: true },
    })
    expect(body.guest_name).toBe('Ana')
    expect(body.guest_phone).toBe('612345678')
    expect(body.guest_email).toBe('ana@example.com')
    expect(body.special_requests).toBe('sin gluten')
  })

  it('leaves the guest phone as typed (the API adds the default prefix)', () => {
    expect(buildGuestBookingBody(base).guest_phone).toBe('612 345 678')
  })

  it('sends null, not an empty string, for a blank email or blank notes', () => {
    const body = buildGuestBookingBody({ ...base, notes: '   ', form: { ...validForm, email: '  ' } })
    expect(body.guest_email).toBeNull()
    expect(body.special_requests).toBeNull()
  })

  it('passes the current locale through', () => {
    expect(buildGuestBookingBody({ ...base, locale: 'en' }).locale).toBe('en')
    expect(buildGuestBookingBody({ ...base, locale: 'zh' }).locale).toBe('zh')
  })
})

describe('readGuestToken', () => {
  it('reads the token from a fragment', () => {
    expect(readGuestToken('#t=abc.def.ghi')).toBe('abc.def.ghi')
  })

  it('works without the leading #', () => {
    expect(readGuestToken('t=abc')).toBe('abc')
  })

  it('keeps the dashes, underscores and dots of a JWT', () => {
    expect(readGuestToken('#t=eyJhbGci-_0.eyJzdWIi-_0.sig-_0')).toBe('eyJhbGci-_0.eyJzdWIi-_0.sig-_0')
  })

  it('finds t among other fragment parameters', () => {
    expect(readGuestToken('#x=1&t=abc&y=2')).toBe('abc')
  })

  it('returns null when there is no token', () => {
    expect(readGuestToken('')).toBeNull()
    expect(readGuestToken('#')).toBeNull()
    expect(readGuestToken('#t=')).toBeNull()
    expect(readGuestToken('#t=   ')).toBeNull()
    expect(readGuestToken('#token=abc')).toBeNull()
    expect(readGuestToken('#nonsense')).toBeNull()
  })
})

describe('guestDoneMessageKey', () => {
  it('points to the email message when the guest gave one', () => {
    expect(guestDoneMessageKey(true)).toBe('guestDoneEmail')
  })

  it('tells a guest with no email to call the restaurant', () => {
    expect(guestDoneMessageKey(false)).toBe('guestDoneNoEmail')
  })
})
