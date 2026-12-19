'use client'

import { useEffect, useRef, useState } from 'react'
import { useParams } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import { MapPin } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { DishCard } from '@/components/takeaway/DishCard'
import { CartDrawer } from '@/components/takeaway/CartDrawer'
import { api } from '@/lib/api'
import { useMoneyFormatter } from '@/hooks/useMoney'
import type { DailyMenu } from '@opendine/types'

interface CartItem {
  menu_item_id: string
  name: string
  price: number
  quantity: number
}

/**
 * `initialMenu` is fetched by the server page and seeded into react-query, so
 * the dishes and prices are present in the served HTML instead of appearing
 * only after hydration. Without it these storefronts were invisible to any
 * crawler that does not run JavaScript.
 */
export default function StorefrontContent({
  initialMenu,
  currency,
}: {
  initialMenu: DailyMenu | null
  currency?: string | null
}) {
  const { slug } = useParams<{ slug: string }>()
  const t = useTranslations('customer')
  const money = useMoneyFormatter(currency)
  const [cart, setCart] = useState<CartItem[]>([])
  const [showCart, setShowCart] = useState(false)

  // Persist the cart per slug so it survives back-navigation from the hosted
  // checkout (the SPA remounts and useState would otherwise reset it) — F-026.
  // Load after mount to avoid an SSR/client hydration mismatch, and only save
  // once loaded so the initial empty state doesn't clobber a stored cart.
  const cartKey = `takeaway-cart:${slug}`
  const cartLoaded = useRef(false)

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(cartKey)
      if (raw) setCart(JSON.parse(raw))
    } catch {
      /* ignore malformed/blocked storage */
    }
    cartLoaded.current = true
  }, [cartKey])

  useEffect(() => {
    if (!cartLoaded.current) return
    try {
      sessionStorage.setItem(cartKey, JSON.stringify(cart))
    } catch {
      /* ignore quota/blocked storage */
    }
  }, [cart, cartKey])

  const { data: menu, isLoading, isError } = useQuery<DailyMenu>({
    queryKey: ['public-menu', slug],
    queryFn: () => api.get(`/api/v1/daily-menu/public/${slug}`).then(r => r.data),
    initialData: initialMenu ?? undefined,
  })

  const totalItems = cart.reduce((s, i) => s + i.quantity, 0)
  const totalPrice = cart.reduce((s, i) => s + i.price * i.quantity, 0)

  const addToCart = (itemId: string, name: string, price: number) =>
    setCart(prev => {
      const existing = prev.find(i => i.menu_item_id === itemId)
      if (existing) return prev.map(i => i.menu_item_id === itemId ? { ...i, quantity: i.quantity + 1 } : i)
      return [...prev, { menu_item_id: itemId, name, price, quantity: 1 }]
    })

  const removeFromCart = (itemId: string) =>
    setCart(prev =>
      prev.map(i => i.menu_item_id === itemId ? { ...i, quantity: Math.max(0, i.quantity - 1) } : i)
          .filter(i => i.quantity > 0)
    )

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#F9F5F0] max-w-lg mx-auto">
        <div className="h-28 bg-stone-200 animate-pulse" />
        <div className="p-4 space-y-3">
          {[1, 2, 3].map(i => <div key={i} className="h-20 bg-white rounded-2xl animate-pulse" />)}
        </div>
      </div>
    )
  }

  if (isError || !menu) {
    return (
      <div className="min-h-screen bg-[#F9F5F0] max-w-lg mx-auto flex flex-col items-center justify-center text-center p-8">
        <p className="text-5xl mb-4">🍽️</p>
        <h2 className="text-xl font-bold text-stone-900 mb-2">{t('noMenuTitle')}</h2>
        <p className="text-stone-400 text-sm">{t('noMenuDesc')}</p>
      </div>
    )
  }

  const menuDateLabel = new Date(menu.menu_date + 'T12:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

  return (
    <div className="min-h-screen bg-[#F9F5F0] max-w-lg mx-auto pb-28">
      {/* Restaurant header */}
      <div className="bg-stone-900 px-5 pt-10 pb-5">
        <div className="inline-flex items-center bg-orange-500 text-white text-[10px] font-semibold rounded-full px-2.5 py-1 mb-3">
          {t('menuDayBadge', { date: menuDateLabel })}
        </div>
        <h1 className="text-xl font-bold text-white leading-tight capitalize">
          {(slug as string).replace(/-/g, ' ')}
        </h1>
        <p className="flex items-center gap-1 text-white/60 text-xs mt-1.5">
          <MapPin size={11} /> {t('pickupInfo')}
        </p>
      </div>

      {/* Dish list */}
      <div className="p-4 space-y-2.5">
        <p className="text-xs font-semibold text-stone-400 uppercase tracking-wider mb-3">
          {t('availableDishes', { count: menu.items.length })}
        </p>
        {menu.items
          .slice()
          .sort((a, b) => a.sort_order - b.sort_order)
          .map(item => (
            <DishCard
              key={item.id}
              item={item}
              quantity={cart.find(i => i.menu_item_id === item.id)?.quantity ?? 0}
              onAdd={() => addToCart(item.id, item.name, Number(item.price))}
              onRemove={() => removeFromCart(item.id)}
              currency={currency}
            />
          ))}
        {/* EU Reg 1169/2011 — allergen notice */}
        <p className="text-[11px] text-stone-400 pt-2 leading-relaxed">
          🌾 {t('allergenNotice')}
        </p>
      </div>

      {/* Sticky cart button */}
      {totalItems > 0 && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 w-full max-w-lg px-4">
          <button
            onClick={() => setShowCart(true)}
            className="w-full bg-orange-500 text-white font-bold rounded-full py-4 flex items-center justify-between px-5 shadow-lg shadow-orange-500/30"
          >
            <span className="bg-orange-600 rounded-full w-7 h-7 flex items-center justify-center text-sm font-bold">
              {totalItems}
            </span>
            <span>{t('viewOrder')}</span>
            <span>{money(totalPrice)}</span>
          </button>
        </div>
      )}

      {showCart && (
        <CartDrawer
          menuId={menu.id}
          slug={slug as string}
          cart={cart.filter(i => i.quantity > 0)}
          currency={currency}
          onClose={() => setShowCart(false)}
        />
      )}
    </div>
  )
}
