import { NextResponse, type NextRequest } from 'next/server'
import { LOCALE_HEADER, localeFromQuery } from './i18n/resolveLocale'

// This app uses cookie-based locale (see src/i18n/request.ts).
// We do NOT use next-intl's createMiddleware because it internally rewrites
// requests to /{locale}/path even with localePrefix:'never', causing 404s for
// all routes since there are no [locale] route groups.
export function middleware(request: NextRequest) {
  // Health checks pass straight through, never redirected.
  if (request.nextUrl.pathname === '/health') {
    return NextResponse.next()
  }

  // Redirect plain HTTP to HTTPS when FORCE_HTTPS=true and a TLS-terminating
  // proxy sets x-forwarded-proto. Off by default: without a proxy (a local
  // `docker compose up`) every request would bounce to an https URL that
  // nothing serves.
  if (
    process.env.FORCE_HTTPS === 'true' &&
    request.headers.get('x-forwarded-proto') === 'http'
  ) {
    const url = request.nextUrl.clone()
    url.protocol = 'https:'
    return NextResponse.redirect(url, { status: 308 })
  }

  // A `?lang=` in the URL (the booking widget embed and its language switch)
  // wins for this request: a cross-site iframe gets no `locale` cookie.
  // See resolveLocale.ts.
  const urlLocale = localeFromQuery(request.nextUrl.searchParams)
  const requestHeaders = new Headers(request.headers)
  requestHeaders.delete(LOCALE_HEADER)
  if (urlLocale) requestHeaders.set(LOCALE_HEADER, urlLocale)
  return NextResponse.next({ request: { headers: requestHeaders } })
}

export const config = {
  matcher: ['/((?!_next|.*\\..*).*)'],
}
