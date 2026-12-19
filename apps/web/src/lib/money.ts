import { intlLocale } from '@/i18n/locales'

/** Used only when a restaurant record carries no currency. */
export const FALLBACK_CURRENCY = 'EUR'

/**
 * Formats an amount in the restaurant's currency for the current UI locale,
 * e.g. formatMoney(12.5, 'EUR', 'es') -> "12,50 €", formatMoney(12.5, 'USD', 'en') -> "$12.50".
 * Accepts the API's decimal strings as well as numbers.
 */
export function formatMoney(
  amount: number | string | null | undefined,
  currency?: string | null,
  locale = 'en',
): string {
  const raw = typeof amount === 'string' ? Number.parseFloat(amount) : (amount ?? 0)
  const value = Number.isFinite(raw) ? raw : 0
  const code = (currency || FALLBACK_CURRENCY).toUpperCase()
  try {
    return new Intl.NumberFormat(intlLocale(locale), { style: 'currency', currency: code }).format(value)
  } catch {
    // Unknown currency code: show the number with the code rather than fail.
    return `${value.toFixed(2)} ${code}`
  }
}
