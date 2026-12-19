import { describe, expect, it } from 'vitest'
import { LOCALE_HEADER, localeFromQuery, resolveRequestLocale } from './resolveLocale'

describe('resolveRequestLocale', () => {
  it('prefers the language in the URL, which survives a cross-site iframe', () => {
    expect(resolveRequestLocale({ header: 'ar', cookie: 'en' })).toBe('ar')
  })

  it('falls back to the cookie, then English', () => {
    expect(resolveRequestLocale({ header: null, cookie: 'en' })).toBe('en')
    expect(resolveRequestLocale({ header: null, cookie: undefined })).toBe('en')
  })

  it('ignores anything that is not an app language', () => {
    expect(resolveRequestLocale({ header: 'xx', cookie: 'fr' })).toBe('fr')
    expect(resolveRequestLocale({ header: 'xx', cookie: 'yy' })).toBe('en')
  })
})

describe('localeFromQuery', () => {
  it('reads ?lang= only when it is an app language', () => {
    expect(localeFromQuery(new URLSearchParams('lang=ar'))).toBe('ar')
    expect(localeFromQuery(new URLSearchParams('lang=EN'))).toBe('en')
    expect(localeFromQuery(new URLSearchParams('lang=xx'))).toBeNull()
    expect(localeFromQuery(new URLSearchParams(''))).toBeNull()
  })

  it('names the request header the middleware sets', () => {
    expect(LOCALE_HEADER).toBe('x-opendine-locale')
  })
})
