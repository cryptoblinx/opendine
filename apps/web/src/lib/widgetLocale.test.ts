import { describe, expect, it } from 'vitest'
import { embedLang, widgetLocaleToSet, withLang } from './widgetLocale'

describe('widgetLocaleToSet', () => {
  it('opens the widget in the restaurant language when the diner chose none', () => {
    expect(widgetLocaleToSet({ default_locale: 'en' }, undefined)).toBe('en')
    expect(widgetLocaleToSet({ default_locale: 'ar' }, undefined)).toBe('ar')
  })

  it('keeps a language the diner already chose', () => {
    expect(widgetLocaleToSet({ default_locale: 'en' }, 'ar')).toBeNull()
  })

  it('treats a language in the URL as already chosen (iframe embeds)', () => {
    expect(widgetLocaleToSet({ default_locale: 'en' }, undefined, 'ar')).toBeNull()
  })

  it('leaves the widget alone for an unknown or missing restaurant language', () => {
    expect(widgetLocaleToSet({ default_locale: 'xx' }, undefined)).toBeNull()
    expect(widgetLocaleToSet({}, undefined)).toBeNull()
    expect(widgetLocaleToSet(undefined, undefined)).toBeNull()
  })

  it('builds the widget URL with the language in it', () => {
    expect(withLang('https://x.test/book/b?foo=1', 'ar')).toBe('https://x.test/book/b?foo=1&lang=ar')
    expect(withLang('https://x.test/book/b?lang=en', 'ar')).toBe('https://x.test/book/b?lang=ar')
  })
})

describe('embedLang', () => {
  it('carries the restaurant language in the embed URL when it is supported', () => {
    expect(embedLang({ default_locale: 'es' })).toBe('es')
    expect(embedLang({ default_locale: 'AR' })).toBe('ar')
    expect(embedLang({ default_locale: 'xx' })).toBeNull()
  })
})
