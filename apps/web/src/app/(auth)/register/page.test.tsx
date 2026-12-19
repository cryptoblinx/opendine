import { readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { NextIntlClientProvider } from 'next-intl'
import { describe, expect, it, vi } from 'vitest'

import ar from '../../../../messages/ar.json'
import de from '../../../../messages/de.json'
import en from '../../../../messages/en.json'
import es from '../../../../messages/es.json'
import fr from '../../../../messages/fr.json'
import it_ from '../../../../messages/it.json'
import zh from '../../../../messages/zh.json'
import RegisterPage from './page'

// The page asks for the app router, which a string render has not mounted.
vi.mock('next/navigation', () => ({ useRouter: () => ({ push: () => undefined }) }))

const MESSAGES = { es, en, fr, de, it: it_, zh, ar }

/**
 * The headline beside the signup form is three messages: a first line, the
 * accented words and what follows them. The page used to write a space between
 * the last two, which is right where words are separated by spaces and wrong in
 * Chinese: «使用 OpenDine ，就在今天», with a gap before the comma. The space now
 * belongs to each language's own message, so the page adds none.
 */
const ACCENT = '<em style="color:var(--accent-2);font-style:italic">'
const HEADLINE: Record<keyof typeof MESSAGES, string> = {
  es: `Empieza con<br/>${ACCENT}OpenDine</em> hoy`,
  en: `Get started with<br/>${ACCENT}OpenDine</em> today`,
  fr: `Démarrez avec<br/>${ACCENT}OpenDine</em> aujourd&#x27;hui`,
  de: `Starte mit<br/>${ACCENT}OpenDine</em> heute`,
  it: `Inizia con<br/>${ACCENT}OpenDine</em> oggi`,
  zh: `立即开始<br/>${ACCENT}使用 OpenDine</em>，就在今天`,
  ar: `ابدأ مع<br/>${ACCENT}OpenDine</em> اليوم`,
}

function headline(locale: keyof typeof MESSAGES): string {
  const html = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <NextIntlClientProvider locale={locale} messages={MESSAGES[locale]} timeZone="Europe/Madrid">
        <RegisterPage />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  )
  const match = html.match(/<h2[^>]*>(.*?)<\/h2>/)
  if (!match) throw new Error(`no headline in the ${locale} signup page`)
  return match[1]
}

describe('signup headline', () => {
  it('covers every locale that ships', () => {
    const shipped = readdirSync(fileURLToPath(new URL('../../../../messages/', import.meta.url)))
      .filter((file) => file.endsWith('.json'))
      .map((file) => file.replace(/\.json$/, ''))
    expect(Object.keys(HEADLINE).sort()).toEqual(shipped.sort())
  })

  it.each(Object.keys(HEADLINE) as (keyof typeof MESSAGES)[])('reads as written in %s', (locale) => {
    expect(headline(locale)).toBe(HEADLINE[locale])
  })

  it('leaves no gap before Chinese punctuation', () => {
    expect(headline('zh').replace(/<[^>]+>/g, '')).not.toMatch(/\s[，。！？、；：]/)
  })

  it('ends on a word in every language, not on a stray space', () => {
    for (const locale of Object.keys(MESSAGES) as (keyof typeof MESSAGES)[]) {
      expect(headline(locale), locale).not.toMatch(/\s$/)
    }
  })
})
