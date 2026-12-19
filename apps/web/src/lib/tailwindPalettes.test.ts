import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'

import tailwindConfig from '../../tailwind.config'

/**
 * Every colour class used in the app must compile to CSS.
 *
 * `theme.extend.colors` once set `green`, `red`, `amber` and `blue` to a plain
 * CSS-variable string. A string REPLACES Tailwind's palette for that name, so
 * `bg-green-100`, `text-red-500` and every other numbered shade generated
 * nothing: badges rendered uncoloured, and white-on-green buttons (the
 * takeaway "Marcar listo" among them) were invisible in production. Nothing
 * fails at build time when a class generates no CSS; this test is the check.
 */

const SRC = join(__dirname, '..')
const colors = (tailwindConfig.theme?.extend?.colors ?? {}) as Record<string, unknown>
const BRAND = ['green', 'red', 'amber', 'blue']
const SHADES = ['50', '100', '200', '300', '400', '500', '600', '700', '800', '900', '950']
const UTILITIES =
  'bg|text|border|ring|ring-offset|from|via|to|fill|stroke|divide|outline|placeholder|accent|caret|decoration|shadow'

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name)
    if (name === 'node_modules' || name === 'logs') return []
    return statSync(full).isDirectory() ? walk(full) : [full]
  })
}

describe('brand colour palettes', () => {
  it.each(BRAND)('%s keeps the brand DEFAULT and has numbered shades', (name) => {
    const palette = colors[name] as Record<string, string>

    expect(typeof palette).toBe('object')
    expect(palette.DEFAULT).toBe(`var(--${name})`)
    for (const shade of ['50', '100', '500', '700', '900']) {
      expect(palette[shade], `${name}-${shade}`).toMatch(/^#/)
    }
  })
})

describe('colour classes in the app', () => {
  it('never use a numbered shade the config does not generate', () => {
    const custom = Object.keys(colors)
    const pattern = new RegExp(
      `\\b(?:${UTILITIES})-(${custom.join('|')})-(${SHADES.join('|')})\\b`,
      'g',
    )

    const missing = walk(SRC)
      .filter((f) => /\.(tsx?|jsx?)$/.test(f) && !/\.test\./.test(f))
      .flatMap((file) =>
        [...readFileSync(file, 'utf-8').matchAll(pattern)]
          .filter(([, name, shade]) => {
            const value = colors[name]
            return typeof value !== 'object' || value === null || !(shade in value)
          })
          .map(([cls]) => `${relative(SRC, file)}: ${cls}`),
      )

    expect(missing).toEqual([])
  })
})
