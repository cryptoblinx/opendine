import { DEFAULT_LOCALE, messageLocale, type MessageLocale } from './locales'

/**
 * The request header the middleware sets from a `?lang=` in the URL.
 *
 * A booking widget embedded on a restaurant's own site runs in a cross-site
 * iframe, where browsers do not send (or Safari refuses outright) the
 * `locale` cookie. The language therefore travels in the URL, and the
 * middleware hands it to request.ts in this header.
 */
export const LOCALE_HEADER = 'x-opendine-locale'

export function localeFromQuery(params: URLSearchParams): MessageLocale | null {
  const raw = params.get('lang')?.trim()
  return raw ? messageLocale(raw) : null
}

/** URL language first, then the cookie, then the default (English). */
export function resolveRequestLocale({
  header,
  cookie,
}: {
  header: string | null | undefined
  cookie: string | null | undefined
}): MessageLocale {
  return (header && messageLocale(header)) || (cookie && messageLocale(cookie)) || DEFAULT_LOCALE
}
