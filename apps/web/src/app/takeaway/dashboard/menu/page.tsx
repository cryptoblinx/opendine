/* eslint-disable @next/next/no-img-element */
'use client'

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, GripVertical, ExternalLink } from 'lucide-react'
import Link from 'next/link'
import { useTranslations } from 'next-intl'
import { MenuUploader, type DishDraft } from '@/components/takeaway/MenuUploader'
import { api, apiErrorDetail } from '@/lib/api'
import type { DailyMenu, Restaurant } from '@opendine/types'
import { useMoneyFormatter } from '@/hooks/useMoney'

export default function TakeawayMenuPage() {
  const t = useTranslations('takeaway')
  const qc = useQueryClient()
  const [mode, setMode] = useState<'list' | 'form'>('list')
  const [formError, setFormError] = useState('')

  const { data: restaurants } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'takeaway'],
    // Narrowed to this product. Unfiltered, `[0]` of the result is whichever
    // restaurant sorts first by name across BOTH products, so an owner of a
    // bar and a restaurant saw the wrong one's name, slug and QR link here.
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'takeaway' } })
        .then(r => r.data),
  })
  const restaurant = restaurants?.[0]
  const money = useMoneyFormatter(restaurant?.currency)

  const { data: todayMenu, isLoading } = useQuery<DailyMenu>({
    queryKey: ['daily-menu', 'today'],
    queryFn: () => api.get('/api/v1/daily-menu/today').then(r => r.data),
    retry: false,
  })

  const publish = useMutation({
    mutationFn: (dishes: DishDraft[]) => {
      const today = new Date().toISOString().split('T')[0]
      const items = dishes.map((d, i) => ({
        name: d.name,
        description: d.description || null,
        price: parseFloat(d.price),
        portions_total: parseInt(d.portions_total),
        photo_url: d.photo_url || null,
        sort_order: i,
      }))
      return api.post('/api/v1/daily-menu', { menu_date: today, items })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['daily-menu'] })
      setMode('list')
      setFormError('')
    },
    onError: (err: unknown) => {
      setFormError(apiErrorDetail(err) ?? t('menuPublishError'))
    },
  })

  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

  if (mode === 'form') {
    return (
      <div className="p-4 space-y-3">
        <div className="flex items-center gap-3 mt-2">
          <button onClick={() => setMode('list')} className="text-stone-400 text-sm">
            {t('backButton')}
          </button>
          <h2 className="font-bold text-stone-900">{t('newMenuTitle')}</h2>
        </div>

        <MenuUploader
          onSubmit={dishes => publish.mutate(dishes)}
          loading={publish.isPending}
        />

        {formError && <p className="text-red-500 text-sm text-center">{formError}</p>}
      </div>
    )
  }

  return (
    <div className="p-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between mt-2">
        <div>
          <h1 className="text-lg font-bold text-stone-900">{t('menuPageTitle')}</h1>
          <p className="text-xs text-stone-400 capitalize">{today}</p>
        </div>
        {todayMenu && restaurant?.slug && (
          <Link
            href={`/takeaway/${restaurant.slug}`}
            target="_blank"
            className="flex items-center gap-1 text-xs text-orange-500 font-medium border border-orange-200 rounded-full px-3 py-1.5"
          >
            <ExternalLink size={11} /> {t('viewPageButton')}
          </Link>
        )}
      </div>

      {/* Loading skeletons */}
      {isLoading && (
        <div className="space-y-2">
          {[1, 2, 3].map(i => (
            <div key={i} className="h-16 bg-stone-100 rounded-2xl animate-pulse" />
          ))}
        </div>
      )}

      {/* Today's menu published */}
      {!isLoading && todayMenu && (
        <>
          <div className="flex items-center justify-between">
            <p className="text-xs text-stone-400">{t('menuDishCount', { count: todayMenu.items.length })}</p>
            <span className="bg-green-100 text-green-700 text-xs font-semibold px-2.5 py-0.5 rounded-full">
              {t('menuStatusPublished')}
            </span>
          </div>

          <div className="space-y-2">
            {todayMenu.items
              .slice()
              .sort((a, b) => a.sort_order - b.sort_order)
              .map(item => (
                <div
                  key={item.id}
                  className="bg-white rounded-2xl border border-stone-100 p-3 flex items-center gap-3"
                >
                  <GripVertical size={16} className="text-stone-300 flex-shrink-0" />
                  <div className="w-11 h-11 bg-orange-50 rounded-xl flex-shrink-0 flex items-center justify-center overflow-hidden">
                    {item.photo_url ? (
                      <img
                        src={item.photo_url}
                        alt={item.name}
                        className="w-full h-full object-cover rounded-xl"
                      />
                    ) : (
                      <span className="text-xl">🍽️</span>
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold text-stone-900 truncate">{item.name}</p>
                    {item.description && (
                      <p className="text-xs text-stone-400 truncate">{item.description}</p>
                    )}
                    <div className="flex items-center gap-2 mt-0.5">
                      <span className="text-xs font-bold text-orange-500">
                        {money(item.price)}
                      </span>
                      <span className="text-xs text-stone-400">
                        {item.portions_remaining} {/* portions count — numeric, no label needed */}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
          </div>

          <button
            onClick={() => setMode('form')}
            className="w-full border border-stone-200 text-stone-600 rounded-full py-2.5 text-sm font-medium"
          >
            {t('republishButton')}
          </button>
        </>
      )}

      {/* No menu yet */}
      {!isLoading && !todayMenu && (
        <div className="text-center py-12">
          <p className="text-4xl mb-3">🍽️</p>
          <p className="text-stone-500 text-sm mb-4">{t('noMenuYet')}</p>
          <button
            onClick={() => setMode('form')}
            className="bg-orange-500 text-white font-bold rounded-full px-6 py-3 text-sm"
          >
            {t('publishMenuButton')}
          </button>
        </div>
      )}

      {/* FAB — add dish when menu already exists */}
      {todayMenu && (
        <button
          onClick={() => setMode('form')}
          className="fixed bottom-20 left-1/2 -translate-x-1/2 bg-orange-500 text-white rounded-full px-5 py-3 text-sm font-bold flex items-center gap-2 shadow-lg shadow-orange-500/30"
        >
          <Plus size={16} /> {t('addDishFab')}
        </button>
      )}
    </div>
  )
}
