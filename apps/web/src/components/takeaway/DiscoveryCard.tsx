'use client'

import Link from 'next/link'
import { useTranslations } from 'next-intl'
import { MapPin, ChevronRight } from 'lucide-react'
import type { DiscoveryRestaurant, DiscoveryItem } from '@opendine/types'
import { useMoneyFormatter } from '@/hooks/useMoney'

interface Props {
  // The discovery feed may carry the restaurant's currency; without it prices
  // use the fallback currency.
  restaurant: DiscoveryRestaurant & { currency?: string | null }
}

export function DiscoveryCard({ restaurant }: Props) {
  const t = useTranslations('discover')
  const money = useMoneyFormatter(restaurant.currency)

  return (
    <Link
      href={`/takeaway/${restaurant.slug}`}
      className="block bg-white rounded-2xl border border-stone-100 shadow-sm p-4 hover:shadow-md transition-shadow active:scale-[0.99]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          {/* Badges row */}
          <div className="flex items-center gap-2 flex-wrap mb-1.5">
            <span className="inline-block bg-emerald-50 text-emerald-700 text-xs font-semibold px-2 py-0.5 rounded-full">
              {t('activeTodayBadge')}
            </span>
            {restaurant.neighborhood && (
              <span className="inline-flex items-center gap-1 text-xs text-stone-400">
                <MapPin size={10} />
                {restaurant.neighborhood}
              </span>
            )}
          </div>

          {/* Name + city */}
          <h3 className="font-bold text-stone-900 text-base leading-tight truncate">
            {restaurant.name}
          </h3>
          <p className="text-xs text-stone-400 mb-3">
            {restaurant.city} · {t('dishCount', { count: restaurant.dish_count })}
          </p>

          {/* Dish pills */}
          <div className="flex flex-wrap gap-1.5">
            {restaurant.dishes.map((dish: DiscoveryItem, i: number) => (
              <div
                key={i}
                className="flex items-center gap-1.5 bg-[#F9F5F0] rounded-lg px-2.5 py-1.5"
              >
                <span className="text-xs text-stone-700 font-medium leading-none">
                  {dish.name}
                </span>
                <span className="text-xs font-bold text-orange-500 leading-none">
                  {money(dish.price)}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Cover image or emoji fallback */}
        {restaurant.cover_image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={restaurant.cover_image_url}
            alt={restaurant.name}
            width={64}
            height={64}
            loading="lazy"
            className="w-16 h-16 rounded-xl object-cover shrink-0"
          />
        ) : (
          <div className="w-16 h-16 rounded-xl bg-orange-50 flex items-center justify-center shrink-0 text-2xl">
            🍽️
          </div>
        )}
      </div>

      {/* CTA row */}
      <div className="flex items-center justify-end mt-3 pt-3 border-t border-stone-50">
        <span className="text-xs font-semibold text-orange-500 flex items-center gap-1">
          {t('viewMenuCta')} <ChevronRight size={12} className="rtl:rotate-180" />
        </span>
      </div>
    </Link>
  )
}
