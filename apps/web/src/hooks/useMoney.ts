'use client'

import { useCallback } from 'react'
import { useLocale } from 'next-intl'
import { useQuery } from '@tanstack/react-query'
import type { Restaurant } from '@opendine/types'
import { api } from '@/lib/api'
import { formatMoney } from '@/lib/money'

/** A formatter bound to a currency and the current UI locale. */
export function useMoneyFormatter(currency?: string | null) {
  const locale = useLocale()
  return useCallback(
    (amount: number | string | null | undefined) => formatMoney(amount, currency, locale),
    [currency, locale],
  )
}

/**
 * Currency of the signed-in owner's takeaway restaurant. Shares the query key
 * the takeaway dashboard pages already use, so it adds no extra request.
 */
export function useTakeawayCurrency(): string | undefined {
  const { data } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'takeaway'],
    queryFn: () =>
      api.get('/restaurants/me', { params: { restaurant_type: 'takeaway' } }).then((r) => r.data),
  })
  return data?.[0]?.currency
}
