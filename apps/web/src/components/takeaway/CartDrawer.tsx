'use client'

import { useState } from 'react'
import { X, Store } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useRouter } from 'next/navigation'
import { useTranslations } from 'next-intl'
import { api, apiErrorDetail } from '@/lib/api'
import type { TakeawayOrder } from '@opendine/types'
import { PRIVACY_URL } from '@/lib/siteUrl'
import { useMoneyFormatter } from '@/hooks/useMoney'

interface CartItem {
  menu_item_id: string
  name: string
  price: number
  quantity: number
}

interface Props {
  menuId: string
  slug: string
  cart: CartItem[]
  onClose: () => void
  currency?: string | null
}

// `checkout_url` is always null: takeaway orders are paid at the bar on
// collection; the app never takes the diner's money.
type OrderCheckoutResponse = {
  order: TakeawayOrder
  checkout_url: null
}

export function CartDrawer({ menuId, slug, cart, onClose, currency }: Props) {
  const router = useRouter()
  const t = useTranslations('customer')
  const money = useMoneyFormatter(currency)
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [pickupTime, setPickupTime] = useState('')
  const [notes, setNotes] = useState('')

  const total = cart.reduce((sum, i) => sum + i.price * i.quantity, 0)

  const placeOrder = useMutation({
    mutationFn: () =>
      api.post<OrderCheckoutResponse>('/api/v1/takeaway-orders', {
        menu_id: menuId,
        customer_name: name,
        customer_phone: phone || undefined,
        pickup_time: pickupTime || undefined,
        notes: notes || undefined,
        items: cart.map(i => ({ menu_item_id: i.menu_item_id, quantity: i.quantity })),
      }).then(r => r.data),
    onSuccess: ({ order }) => {
      // The order is now created server-side; drop the persisted cart so a
      // back-navigation can't resubmit it as a duplicate (F-026).
      try {
        sessionStorage.removeItem(`takeaway-cart:${slug}`)
      } catch {
        /* ignore blocked storage */
      }
      router.push(
        `/takeaway/${slug}/confirmation?id=${order.id}&order=${order.order_number}&name=${encodeURIComponent(order.customer_name)}&total=${order.total_price}`
      )
    },
  })

  const inputClass = "w-full px-4 py-3 rounded-xl border border-stone-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-orange-400 focus:border-transparent"

  return (
    <div className="fixed inset-0 z-50 flex flex-col justify-end max-w-lg mx-auto left-1/2 -translate-x-1/2 w-full">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative bg-white rounded-t-3xl max-h-[88vh] overflow-y-auto">
        {/* Handle */}
        <div className="flex justify-center pt-3 pb-1">
          <div className="w-9 h-1 bg-stone-200 rounded-full" />
        </div>

        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-stone-100">
          <h2 className="text-base font-bold text-stone-900">{t('cartTitle')}</h2>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-full border border-stone-200 flex items-center justify-center text-stone-400"
          >
            <X size={14} />
          </button>
        </div>

        {/* Receipt */}
        <div className="px-5 py-4 border-b border-stone-100">
          {cart.map(item => (
            <div key={item.menu_item_id} className="flex justify-between text-sm py-1.5">
              <span className="text-stone-600">{item.quantity}x {item.name}</span>
              <span className="font-medium text-stone-800">{money(item.price * item.quantity)}</span>
            </div>
          ))}
          <div className="flex justify-between font-bold text-base pt-3 mt-1 border-t border-stone-100">
            <span>{t('cartTotal')}</span>
            <span className="text-orange-500">{money(total)} <span className="text-xs font-normal text-stone-400">{t('cartTaxIncluded')}</span></span>
          </div>
        </div>

        {/* Form */}
        <div className="px-5 py-4 space-y-3">
          <input
            placeholder={t('cartNamePlaceholder')}
            value={name}
            onChange={e => setName(e.target.value)}
            className={inputClass}
          />
          <input
            placeholder={t('cartPhonePlaceholder')}
            type="tel"
            value={phone}
            onChange={e => setPhone(e.target.value)}
            className={inputClass}
          />
          <input
            placeholder={t('cartPickupTimePlaceholder')}
            value={pickupTime}
            onChange={e => setPickupTime(e.target.value)}
            className={inputClass}
          />
          <input
            placeholder={t('cartNotesPlaceholder')}
            value={notes}
            onChange={e => setNotes(e.target.value)}
            className={inputClass}
          />
        </div>

        {/* Error */}
        {placeOrder.isError && (
          <p className="text-red-500 text-sm px-5 pb-2">
            {apiErrorDetail(placeOrder.error) ?? t('cartError')}
          </p>
        )}

        {/* Privacy notice at the point of data collection (GDPR art. 13) */}
        <p className="mx-5 mb-2 text-[11px] text-stone-400 leading-relaxed">
          {t('cartPrivacyNotice')}
          {PRIVACY_URL && (
            <>
              {' '}
              <a href={PRIVACY_URL} className="underline hover:text-stone-600" target="_blank" rel="noopener noreferrer">
                {t('cartPrivacyMore')}
              </a>
            </>
          )}
        </p>

        {/* How payment works */}
        <div className="mx-5 mb-3 bg-stone-50 rounded-xl px-4 py-2.5 flex items-center justify-center gap-2 text-xs text-stone-500">
          <Store size={11} className="text-stone-400 flex-shrink-0" />
          {t('cartPayAtBarInfo')}
        </div>

        {/* CTA */}
        <div className="px-5 pb-8">
          <button
            onClick={() => placeOrder.mutate()}
            disabled={!name || placeOrder.isPending}
            className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold rounded-full py-4 text-base transition-colors"
          >
            {placeOrder.isPending
              ? t('cartSubmitting')
              : t('cartOrderButton', { price: money(total) })}
          </button>
          <p className="text-xs text-center text-stone-400 mt-2">
            {t('cartPayAtBarDisclaimer')}
          </p>
        </div>
      </div>
    </div>
  )
}
