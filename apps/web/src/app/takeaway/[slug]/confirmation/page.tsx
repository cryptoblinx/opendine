'use client'

import { useEffect } from 'react'
import { useSearchParams, useParams } from 'next/navigation'
import Link from 'next/link'
import { MapPin, Clock, Check, Loader2, AlertCircle, ChefHat, PartyPopper } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { ticketPollInterval, ticketState, type TicketState } from '@/lib/ticketState'
import { APP_NAME } from '@/lib/siteUrl'
import { useMoneyFormatter } from '@/hooks/useMoney'

type OrderStatus = {
  order_number: string
  customer_name: string
  total_price: string
  payment_status: string
  status: string
}

const ICON: Record<TicketState, { icon: typeof Check; ring: string; color: string; spin?: boolean }> = {
  loading: { icon: Loader2, ring: 'bg-orange-50 border-orange-200', color: 'text-orange-400', spin: true },
  payment_pending: { icon: Loader2, ring: 'bg-orange-50 border-orange-200', color: 'text-orange-400', spin: true },
  preparing: { icon: ChefHat, ring: 'bg-orange-100 border-orange-400', color: 'text-orange-500' },
  // `green` and `red` are single theme colours (var(--green), var(--red)) with
  // no numbered shades in tailwind.config.ts: green-100 or red-500 compile to
  // nothing, so tints are mixed from the theme colour instead.
  ready: { icon: Check, ring: 'bg-[color-mix(in_oklab,var(--green)_14%,white)] border-green', color: 'text-green' },
  picked_up: { icon: PartyPopper, ring: 'bg-stone-100 border-stone-300', color: 'text-stone-500' },
  cancelled: { icon: AlertCircle, ring: 'bg-[color-mix(in_oklab,var(--red)_10%,white)] border-red', color: 'text-red' },
  payment_failed: { icon: AlertCircle, ring: 'bg-[color-mix(in_oklab,var(--red)_10%,white)] border-red', color: 'text-red' },
}

export default function ConfirmacionPage() {
  const { slug } = useParams<{ slug: string }>()
  const t = useTranslations('customer')
  const params = useSearchParams()
  const orderId = params.get('id')

  // Follows the ORDER, not just the payment: the diner is waiting for the bar
  // to tap "Listo", and this page is the only place they can learn it. Checks
  // every few seconds until there is nothing left to wait for (ticketState.ts).
  // react-query pauses the interval while the tab is hidden.
  const { data, isError } = useQuery<OrderStatus>({
    queryKey: ['takeaway-order-status', orderId],
    queryFn: () =>
      api.get<OrderStatus>(`/api/v1/takeaway-orders/status/${orderId}`).then(r => r.data),
    enabled: !!orderId,
    refetchInterval: query => ticketPollInterval(ticketState(query.state.data)),
  })

  // The order status carries no currency: read it from the public restaurant.
  const { data: restaurant } = useQuery<{ currency?: string | null }>({
    queryKey: ['restaurant-slug', slug],
    queryFn: () => api.get(`/restaurants/slug/${encodeURIComponent(slug)}`).then(r => r.data),
    enabled: !!slug,
    staleTime: Infinity,
  })
  const money = useMoneyFormatter(restaurant?.currency)

  const state = ticketState(data)

  // A diner waiting in another tab sees the tab title change.
  useEffect(() => {
    if (state === 'ready') document.title = `✅ ${t('confirmReadyTitle')}`
  }, [state, t])

  // Fall back to URL params only for display continuity while loading.
  const orderNumber = data?.order_number ?? params.get('order') ?? '----'
  const customerName = data?.customer_name ?? params.get('name') ?? ''
  const total = data?.total_price ?? params.get('total') ?? '0'

  // No id, or the order genuinely doesn't exist → neutral not-found (never a
  // faked success screen).
  if (!orderId || isError) {
    return (
      <div className="min-h-screen bg-[#F9F5F0] max-w-lg mx-auto px-4 py-8 flex flex-col items-center">
        <p className="text-xl font-bold text-orange-500 mb-8">{APP_NAME}</p>
        <div className="w-20 h-20 rounded-full bg-stone-100 border-2 border-stone-300 flex items-center justify-center mb-5">
          <AlertCircle size={36} className="text-stone-400" strokeWidth={2.5} />
        </div>
        <p className="text-lg font-bold text-stone-900 mb-6">{t('confirmNotFound')}</p>
        <Link
          href={`/takeaway/${slug}`}
          className="w-full text-center border border-stone-200 text-stone-600 font-medium rounded-full py-3 text-sm hover:bg-white transition-colors"
        >
          {t('confirmBackButton')}
        </Link>
      </div>
    )
  }

  const title = {
    loading: t('confirmLoading'),
    payment_pending: t('confirmPendingLabel'),
    preparing: customerName ? t('confirmTitleWithName', { name: customerName }) : t('confirmTitle'),
    ready: t('confirmReadyTitle'),
    picked_up: t('confirmPickedUpTitle'),
    cancelled: t('confirmCancelledTitle'),
    payment_failed: t('confirmFailedLabel'),
  }[state]

  const subtitle = {
    loading: '',
    payment_pending: t('confirmPending'),
    preparing: t('confirmSubtitle'),
    ready: t('confirmReadySubtitle', { number: orderNumber }),
    picked_up: t('confirmPickedUpSubtitle'),
    cancelled: t('confirmCancelledSubtitle'),
    payment_failed: t('confirmFailed'),
  }[state]

  const { icon: Icon, ring, color, spin } = ICON[state]
  const numberColor = state === 'ready' ? 'text-green' : 'text-orange-500'

  return (
    <div className="min-h-screen bg-[#F9F5F0] max-w-lg mx-auto px-4 py-8 flex flex-col items-center">
      <p className="text-xl font-bold text-orange-500 mb-8">{APP_NAME}</p>

      <div className={`w-20 h-20 rounded-full border-2 flex items-center justify-center mb-5 ${ring}`}>
        <Icon size={36} className={`${color} ${spin ? 'animate-spin' : ''}`} strokeWidth={2.5} />
      </div>

      {/* Order number */}
      <p className="text-xs text-stone-400 uppercase tracking-wider mb-1">{t('confirmOrderLabel')}</p>
      <p className={`text-7xl font-bold font-mono leading-none mb-5 ${numberColor}`}>{orderNumber}</p>

      {/* aria-live so a screen reader announces "ready" without a reload */}
      <div aria-live="polite" className="flex flex-col items-center">
        <p className="text-lg font-bold text-stone-900 mb-1 text-center">{title}</p>
        {subtitle && (
          <p className="text-sm text-stone-500 text-center mb-6 leading-relaxed px-4">{subtitle}</p>
        )}
      </div>

      {/* Summary card */}
      <div className="bg-white rounded-2xl border border-stone-100 w-full p-4 mb-4 shadow-sm">
        <div className="flex items-center gap-2 mb-3 pb-3 border-b border-stone-100">
          <MapPin size={14} className="text-stone-400 flex-shrink-0" />
          <p className="text-sm font-semibold text-stone-900 capitalize">
            {(slug as string).replace(/-/g, ' ')}
          </p>
        </div>
        <div className="flex justify-between text-sm pt-1">
          <span className="text-stone-500">{t('confirmTotal')}</span>
          <span className="font-bold text-orange-500">{money(total)}</span>
        </div>
        <div className="flex items-center gap-1.5 mt-2 text-xs text-stone-400">
          <Clock size={11} /> {t('confirmPickupNote', { number: orderNumber })}
        </div>
      </div>

      {/* Info pills */}
      <div className="grid grid-cols-2 gap-3 w-full mb-6">
        <div className="bg-white rounded-2xl border border-stone-100 p-3 text-center shadow-sm">
          <Check size={20} className="text-green mx-auto mb-1" />
          <p className="text-xs text-stone-500">{t('confirmPayAtPickup')}</p>
        </div>
        <div className="bg-white rounded-2xl border border-stone-100 p-3 text-center shadow-sm">
          <MapPin size={20} className="text-orange-500 mx-auto mb-1" />
          <p className="text-xs text-stone-500">{t('confirmPickupHere')}</p>
        </div>
      </div>

      <Link
        href={`/takeaway/${slug}`}
        className="w-full text-center border border-stone-200 text-stone-600 font-medium rounded-full py-3 text-sm hover:bg-white transition-colors"
      >
        {t('confirmBackButton')}
      </Link>

      <p className="text-[10px] text-stone-300 mt-6">{t('confirmFooter')}</p>
    </div>
  )
}
