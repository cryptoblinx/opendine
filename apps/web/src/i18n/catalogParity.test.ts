import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { IntlMessageFormat } from 'intl-messageformat'

import { SUPPORTED_LOCALES, intlLocale } from './locales'

const messagesDir = fileURLToPath(new URL('../../messages/', import.meta.url))

function leaves(value: unknown, prefix = ''): Record<string, string> {
  if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
    return Object.entries(value as Record<string, unknown>).reduce<Record<string, string>>((acc, [key, child]) => {
      const path = prefix ? `${prefix}.${key}` : key
      Object.assign(acc, leaves(child, path))
      return acc
    }, {})
  }
  return { [prefix]: String(value) }
}

/** `{name}` or `{name, type}`, not the `{` that opens a plural branch (`{Te queda…}`). */
function placeholderNames(message: string): string[] {
  return [...message.matchAll(/\{(\w+)(?:,|\})/g)].map((match) => match[1]).filter((name) => name !== 'plural').sort()
}

describe('message catalogs', () => {
  const files = readdirSync(messagesDir).filter((file) => file.endsWith('.json')).map((file) => file.replace(/\.json$/, '')).sort()
  const es = leaves(JSON.parse(readFileSync(`${messagesDir}es.json`, 'utf8')))
  const esKeys = Object.keys(es).sort()

  it('ships exactly the supported locales', () => {

    expect(files).toEqual([...SUPPORTED_LOCALES].sort())
  })

  it.each(files.filter((locale) => locale !== 'es'))('%s has the same keys as es.json', (locale) => {
    const messages = leaves(JSON.parse(readFileSync(`${messagesDir}${locale}.json`, 'utf8')))
    expect(Object.keys(messages).sort()).toEqual(esKeys)
  })

  it('ar ICU messages parse and keep placeholders', () => {
    const ar = leaves(JSON.parse(readFileSync(`${messagesDir}ar.json`, 'utf8')))
    const pluralCategories = ['zero', 'one', 'two', 'few', 'many', 'other']

    for (const [key, spanish] of Object.entries(es)) {
      const arabic = ar[key]
      expect(arabic, key).toBeTruthy()
      expect(placeholderNames(arabic), key).toEqual(placeholderNames(spanish))
      if (spanish.includes('plural,')) {
        for (const category of pluralCategories) {
          expect(arabic, key).toContain(`${category} {`)
        }
      }
      if (spanish.includes('{') || arabic.includes('{')) {
        expect(() => new IntlMessageFormat(arabic, intlLocale('ar')), key).not.toThrow()
      }
    }
  })

  it('formats Arabic numbers with Western digits', () => {
    expect(intlLocale('ar')).toBe('ar-u-nu-latn')
    expect(new Intl.NumberFormat(intlLocale('ar')).format(1234)).toBe('1,234')
  })
})
