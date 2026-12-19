/** What `getErrorMessage` says when the API gave nothing a person can read.
 *
 *  `api.ts` runs outside React, so it cannot call `useTranslations`. These are
 *  copies of `errors.*` in `messages/*.json` (errorMessages.test.ts keeps them
 *  equal), so no screen ever shows the API address, an env variable or axios's
 *  English "Request failed with status code 500". */

import type { AppLocale } from '@/i18n/locales'

export type FallbackKind = 'network' | 'failed'

export const FALLBACK_ERRORS: Record<AppLocale, Record<FallbackKind, string>> = {
  es: { network: 'No hemos podido conectar. Inténtalo de nuevo en un momento.', failed: 'Algo ha fallado por nuestra parte. Vuelve a intentarlo.' },
  en: { network: "We couldn't connect. Please try again in a moment.", failed: 'Something went wrong on our side. Please try again.' },
  fr: { network: 'Connexion impossible. Réessayez dans un instant.', failed: 'Un problème est survenu de notre côté. Réessayez.' },
  de: { network: 'Keine Verbindung möglich. Versuche es gleich noch einmal.', failed: 'Bei uns ist etwas schiefgelaufen. Versuche es noch einmal.' },
  it: { network: 'Impossibile connettersi. Riprova tra un momento.', failed: 'Qualcosa non ha funzionato da parte nostra. Riprova.' },
  zh: { network: '无法连接，请稍后重试。', failed: '我们这边出了点问题，请重试。' },
  ar: { network: 'تعذّر الاتصال. حاول مرة أخرى بعد قليل.', failed: 'حدث خطأ من جهتنا. حاول مرة أخرى.' },
}

/** The page's language, from <html lang> (set by the root layout; `ar-AE` for Arabic). */
function pageLocale(): string {
  if (typeof document === 'undefined') return 'es'
  return (document.documentElement.lang || 'es').slice(0, 2).toLowerCase()
}

export function fallbackError(kind: FallbackKind, locale: string = pageLocale()): string {
  const messages = FALLBACK_ERRORS[locale as AppLocale] ?? FALLBACK_ERRORS.es
  return messages[kind]
}
