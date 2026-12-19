import { isAppLocale } from '@/i18n/locales'

type RestaurantLocale = { default_locale?: string | null } | undefined

/** The restaurant's own language, when it is one the app ships. */
function restaurantLanguage(restaurant: RestaurantLocale): string | null {
  const wanted = restaurant?.default_locale?.toLowerCase()
  return wanted && isAppLocale(wanted) ? wanted : null
}

/**
 * The language a booking widget should switch to, or null to leave it alone.
 *
 * Only when the diner has not chosen a language yet (no `?lang=` in the URL
 * and no `locale` cookie): then it opens in the restaurant's own language.
 */
export function widgetLocaleToSet(
  restaurant: RestaurantLocale,
  cookieLocale: string | undefined,
  urlLocale?: string | null,
): string | null {
  if (cookieLocale || urlLocale) return null
  return restaurantLanguage(restaurant)
}

/** The language an embed snippet carries in its URL, or null when unknown. */
export function embedLang(restaurant: RestaurantLocale): string | null {
  return restaurantLanguage(restaurant)
}

export function readLocaleCookie(cookie: string): string | undefined {
  const match = cookie.match(/(?:^|;\s*)locale=([^;]+)/)
  return match?.[1]
}

/** Same cookie the language switcher and the booking widget set. */
export function writeLocaleCookie(locale: string): void {
  document.cookie = `locale=${locale}; path=/; max-age=31536000; SameSite=Lax`
}

/**
 * `url` with `?lang=` set. The widget carries its language in the URL because
 * an embed on the restaurant's own site is a cross-site iframe, where the
 * `locale` cookie is not sent (see i18n/resolveLocale.ts).
 */
export function withLang(url: string, locale: string): string {
  const parsed = new URL(url)
  parsed.searchParams.set('lang', locale)
  return parsed.toString()
}

/** Reload the widget in `locale`: in the URL for iframes, in the cookie for first-party visits. */
export function switchWidgetLanguage(locale: string): void {
  writeLocaleCookie(locale)
  window.location.replace(withLang(window.location.href, locale))
}
