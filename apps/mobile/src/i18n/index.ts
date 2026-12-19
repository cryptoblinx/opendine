import { I18n } from 'i18n-js'
import { getLocales } from 'expo-localization'
import { enUS, es as esLocale } from 'date-fns/locale'
import type { Locale } from 'date-fns'
import en from './en'
import es from './es'

const i18n = new I18n({ en, es })

const deviceLocale = getLocales()[0]?.languageCode ?? 'en'
i18n.locale = deviceLocale === 'es' ? 'es' : 'en'
i18n.enableFallback = true
i18n.defaultLocale = 'en'

export function t(scope: string, options?: Record<string, unknown>): string {
  return i18n.t(scope, options)
}

/** date-fns locale matching the active UI language. */
export function dateLocale(): Locale {
  return i18n.locale === 'es' ? esLocale : enUS
}

export { i18n }
