/**
 * UI locale codes. The cookie and the message files use these short codes.
 * Arabic formats with Western digits: Intl formatters use `ar-u-nu-latn`.
 * That tag is what next-intl stores as `locale`, because ICU `#`
 * placeholders format numbers with the locale's numbering system and there is
 * no separate numbering option. `appLocale()` maps it back to `ar`.
 */
export const SUPPORTED_LOCALES = ['en', 'es', 'fr', 'it', 'de', 'zh', 'ar'] as const
export type AppLocale = (typeof SUPPORTED_LOCALES)[number]

/** A locale with a message catalog. */
export type MessageLocale = AppLocale

/** Language for visitors who have not chosen one. */
export const DEFAULT_LOCALE: AppLocale = 'en'

export const LOCALE_OPTIONS = [
  { code: 'en', iso: 'gb', label: 'EN', name: 'English' },
  { code: 'es', iso: 'es', label: 'ES', name: 'Español' },
  { code: 'fr', iso: 'fr', label: 'FR', name: 'Français' },
  { code: 'it', iso: 'it', label: 'IT', name: 'Italiano' },
  { code: 'de', iso: 'de', label: 'DE', name: 'Deutsch' },
  { code: 'zh', iso: 'cn', label: 'ZH', name: '中文' },
  { code: 'ar', iso: 'ae', label: 'AR', name: 'العربية' },
] as const

const INTL_LOCALE: Record<AppLocale, string> = {
  en: 'en',
  es: 'es',
  fr: 'fr',
  it: 'it',
  de: 'de',
  zh: 'zh',
  ar: 'ar-u-nu-latn',
}

export function isAppLocale(value: string): value is AppLocale {
  return (SUPPORTED_LOCALES as readonly string[]).includes(value)
}

/** A locale with a message catalog, in its canonical case, or null. */
export function messageLocale(value: string): MessageLocale | null {
  const lower = value.toLowerCase()
  return isAppLocale(lower) ? lower : null
}

/** Short catalog code (`ar`), including when next-intl reports `ar-u-nu-latn`. */
export function appLocale(locale: string): AppLocale {
  const short = locale.toLowerCase().split('-')[0]
  return isAppLocale(short) ? short : DEFAULT_LOCALE
}

/** BCP 47 tag for `Intl.*` and next-intl. Arabic uses Latin digits. */
export function intlLocale(locale: string): string {
  return INTL_LOCALE[appLocale(locale)]
}
