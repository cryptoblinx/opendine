import { getRequestConfig } from 'next-intl/server'
import { cookies, headers } from 'next/headers'
import { intlLocale } from './locales'
import { loadMessages } from './messages'
import { LOCALE_HEADER, resolveRequestLocale } from './resolveLocale'

export default getRequestConfig(async () => {
  const cookieStore = await cookies()
  const headerStore = await headers()
  // A `?lang=` in the URL (set into LOCALE_HEADER by the middleware) beats
  // the cookie: embedded in another site's iframe, there is no cookie.
  const locale = resolveRequestLocale({
    header: headerStore.get(LOCALE_HEADER),
    cookie: cookieStore.get('locale')?.value,
  })

  return {
    // `ar` formats as ar-AE with Western digits. See locales.ts.
    locale: intlLocale(locale),
    messages: await loadMessages(locale),
  }
})
