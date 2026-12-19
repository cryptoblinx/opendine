'use client'

import { useState, useMemo } from 'react'
import Link from 'next/link'
import { useTranslations } from 'next-intl'
import { Search } from 'lucide-react'
import { DiscoveryCard } from '@/components/takeaway/DiscoveryCard'
import { SiteNav } from '@/components/layout/SiteNav'
import { SiteFooter } from '@/components/layout/SiteFooter'
import type { DiscoveryRestaurant } from '@opendine/types'

/**
 * The bar list arrives already fetched from the server page, so the cards are
 * present in the served HTML and are crawlable. Only the city / neighbourhood
 * filtering stays client-side — it is pure UI over data we already hold.
 */
export default function DiscoverContent({
  restaurants,
}: {
  restaurants: DiscoveryRestaurant[]
}) {
  const t = useTranslations('discover')
  const [city, setCity] = useState('')
  const [neighborhood, setNeighborhood] = useState('')

  const filtered = useMemo(() => {
    return restaurants.filter(r => {
      if (city && !r.city.toLowerCase().includes(city.toLowerCase())) return false
      if (neighborhood && !(r.neighborhood ?? '').toLowerCase().includes(neighborhood.toLowerCase())) return false
      return true
    })
  }, [restaurants, city, neighborhood])

  const inputClass =
    'flex-1 text-sm bg-transparent outline-none text-stone-800 placeholder:text-stone-400'

  return (
    <div className="min-h-screen bg-[#F9F5F0]">
      <SiteNav activePage="discover" />

      {/* Hero */}
      <div className="bg-stone-900 pt-32 pb-12 px-4 text-center">
        <span className="inline-block bg-orange-500 text-white text-xs font-bold px-3 py-1 rounded-full mb-4 uppercase tracking-widest">
          {t('badge')}
        </span>
        <h1 className="text-3xl md:text-4xl font-black text-white mb-3 font-epilogue leading-tight">
          {t('heroTitle')}
        </h1>
        <p className="text-stone-400 text-sm max-w-sm mx-auto">{t('heroSubtitle')}</p>
      </div>

      {/* Filter card */}
      <div className="max-w-2xl mx-auto px-4 -mt-6 relative z-10">
        <div className="bg-white rounded-2xl border border-stone-100 shadow-md p-4 flex flex-col sm:flex-row gap-3">
          <div className="flex items-center gap-2 flex-1 border border-stone-200 rounded-xl px-3 py-2.5">
            <Search size={14} className="text-stone-400 shrink-0" />
            <input
              className={inputClass}
              placeholder={t('cityPlaceholder')}
              value={city}
              onChange={e => setCity(e.target.value)}
            />
          </div>
          <div className="flex items-center gap-2 flex-1 border border-stone-200 rounded-xl px-3 py-2.5">
            <Search size={14} className="text-stone-400 shrink-0" />
            <input
              className={inputClass}
              placeholder={t('neighborhoodPlaceholder')}
              value={neighborhood}
              onChange={e => setNeighborhood(e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Results */}
      <div className="max-w-2xl mx-auto px-4 py-8">
        {filtered.length === 0 ? (
          <div className="text-center py-16">
            <p className="text-4xl mb-4">🍽️</p>
            <p className="text-stone-700 font-semibold mb-2">{t('noResults')}</p>
            <p className="text-stone-400 text-sm mb-8 max-w-xs mx-auto">{t('noResultsSub')}</p>
            <Link
              href="/takeaway"
              className="text-sm font-semibold text-orange-500 hover:text-orange-600 transition-colors"
            >
              {t('registerBarCta')}
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {filtered.map(restaurant => (
              <DiscoveryCard key={restaurant.slug} restaurant={restaurant} />
            ))}
          </div>
        )}
      </div>

      <SiteFooter />
    </div>
  )
}
