/* eslint-disable @next/next/no-img-element */
'use client'

import { Minus, Plus } from 'lucide-react'
import { useTranslations } from 'next-intl'
import type { DailyMenuItem } from '@opendine/types'
import { useMoneyFormatter } from '@/hooks/useMoney'

interface Props {
  item: DailyMenuItem
  quantity: number
  onAdd: () => void
  onRemove: () => void
  currency?: string | null
}

export function DishCard({ item, quantity, onAdd, onRemove, currency }: Props) {
  const t = useTranslations('customer')
  const money = useMoneyFormatter(currency)
  const soldOut = item.portions_remaining === 0

  return (
    <div className={`bg-white rounded-2xl border border-stone-100 p-3 flex items-center gap-3 ${soldOut ? 'opacity-55' : ''}`}>
      {/* Photo */}
      <div className="w-16 h-16 rounded-xl bg-orange-50 flex-shrink-0 overflow-hidden relative flex items-center justify-center">
        {item.photo_url ? (
          <img src={item.photo_url} alt={item.name} width={64} height={64} loading="lazy" className="w-full h-full object-cover" />
        ) : (
          <span className="text-2xl">🍽️</span>
        )}
        {soldOut && (
          <div className="absolute inset-0 bg-black/45 rounded-xl flex items-center justify-center">
            <span className="text-white text-[9px] font-bold">{t('soldOut')}</span>
          </div>
        )}
      </div>

      {/* Info */}
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-stone-900 leading-tight">{item.name}</p>
        {item.description && (
          <p className="text-xs text-stone-400 mt-0.5 line-clamp-1">{item.description}</p>
        )}
        <div className="flex items-center gap-2 mt-1">
          <span className="text-sm font-bold text-orange-500">{money(item.price)}</span>
          {!soldOut && (
            <span className="text-[10px] text-stone-400">{t('portionsLeft', { count: item.portions_remaining })}</span>
          )}
        </div>
      </div>

      {/* Quantity controls */}
      {!soldOut && (
        <div className="flex items-center gap-2 flex-shrink-0">
          {quantity > 0 && (
            <button
              type="button"
              onClick={onRemove}
              aria-label={t('removeDishAria', { name: item.name })}
              className="w-7 h-7 rounded-full border border-stone-200 bg-white flex items-center justify-center"
            >
              <Minus size={12} className="text-stone-500" />
            </button>
          )}
          {quantity > 0 && (
            <span className="text-sm font-bold text-stone-900 min-w-[16px] text-center">{quantity}</span>
          )}
          {/* Icon-only buttons: without a label a screen reader announces
              every one of them as just "button". */}
          <button
            type="button"
            onClick={onAdd}
            aria-label={t('addDishAria', { name: item.name })}
            className="w-7 h-7 rounded-full bg-orange-500 flex items-center justify-center"
          >
            <Plus size={12} className="text-white" />
          </button>
        </div>
      )}
    </div>
  )
}
