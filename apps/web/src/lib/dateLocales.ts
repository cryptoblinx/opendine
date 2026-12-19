import { es, enUS, fr, it, de, zhCN, arSA } from 'date-fns/locale'
import type { Locale } from 'date-fns'

/**
 * date-fns has no ar-AE locale. ar-SA is the Gulf Arabic locale (month and
 * weekday names). Day numbers from date-fns stay Western digits.
 */
export const DATE_FNS_LOCALE_MAP: Record<string, Locale> = {
  es,
  en: enUS,
  fr,
  it,
  de,
  zh: zhCN,
  ar: arSA,
}
