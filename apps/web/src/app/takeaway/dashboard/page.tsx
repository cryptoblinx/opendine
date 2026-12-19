'use client'

import { useQuery } from '@tanstack/react-query'
import Link from 'next/link'
import { ExternalLink, Package, Share2 } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'
import { StatsCard } from '@/components/takeaway/StatsCard'
import { OnboardingChecklist } from '@/components/takeaway/OnboardingChecklist'
import { useTakeawayStats } from '@/hooks/useTakeawayStats'
import type { DailyMenu, Restaurant, TakeawayOrder } from '@opendine/types'
import { storefrontUrl } from '@/lib/siteUrl'
import { useMoneyFormatter } from '@/hooks/useMoney'

export default function TakeawayDashboardHome() {
  const t = useTranslations('takeaway')
  const tStats = useTranslations('takeawayStats')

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

  const { data: todayMenu } = useQuery<DailyMenu>({
    queryKey: ['daily-menu', 'today'],
    queryFn: () => api.get('/api/v1/daily-menu/today').then(r => r.data),
    retry: false,
  })

  const { data: orders } = useQuery<TakeawayOrder[]>({
    queryKey: ['takeaway-orders'],
    queryFn: () => api.get('/api/v1/takeaway-orders').then(r => r.data),
    refetchInterval: 5_000,
  })

  const todayOrders = orders ?? []
  const pendingCount = todayOrders.filter(o => o.status === 'pending' || o.status === 'ready').length
  const totalRevenue = todayOrders.reduce((s, o) => s + Number(o.total_price), 0)

  const todayIso = new Date().toISOString().split('T')[0]
  const { data: todayStats } = useTakeawayStats(todayIso, todayIso)

  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

  const stats = [
    { label: t('statOrdersToday'), value: String(todayOrders.length) },
    { label: t('statRevenue'), value: money(totalRevenue) },
    { label: t('statPortions'), value: String(todayOrders.reduce((s, o) => s + o.items.reduce((si, i) => si + i.quantity, 0), 0)) },
    { label: t('statPending'), value: String(pendingCount), highlight: pendingCount > 0 },
  ]

  return (
    <div className="p-4 space-y-4">
      <div className="mt-2">
        <h1 className="text-lg font-bold text-stone-900">{t('homeGreeting', { name: restaurant?.name ?? t('homeGreetingFallback') })}</h1>
        <p className="text-sm text-stone-400 capitalize">{today}</p>
      </div>

      {/* Onboarding checklist — hidden once all steps done */}
      <OnboardingChecklist
        hasMenu={!!todayMenu}
        hasOrders={todayOrders.length > 0}
      />

      {/* Today stats from /orders/stats — richer data */}
      {todayStats && todayStats.order_count > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <StatsCard label={tStats('cards.orders')} value={String(todayStats.order_count)} />
          <StatsCard label={tStats('cards.revenue')} value={money(todayStats.revenue)} />
          <StatsCard
            label={tStats('cards.avgTicket')}
            value={money(todayStats.avg_ticket)}
            sub={todayStats.top_dishes[0] ? `🔥 ${todayStats.top_dishes[0].name}` : undefined}
          />
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3">
        {stats.map(stat => (
          <div key={stat.label} className="bg-white rounded-2xl border border-stone-100 p-4">
            <p className="text-xs text-stone-400 mb-1">{stat.label}</p>
            <p className={`text-2xl font-bold ${stat.highlight ? 'text-orange-500' : 'text-stone-900'}`}>
              {stat.value}
            </p>
          </div>
        ))}
      </div>

      {/* Menu status */}
      <div className="bg-white rounded-2xl border border-stone-100 p-4">
        <div className="flex items-center justify-between mb-3">
          <p className="font-semibold text-stone-900 text-sm">{t('menuTodayTitle')}</p>
          {todayMenu ? (
            <span className="bg-green-100 text-green-700 text-xs font-semibold px-2.5 py-0.5 rounded-full">{t('menuStatusPublished')}</span>
          ) : (
            <span className="bg-orange-100 text-orange-700 text-xs font-semibold px-2.5 py-0.5 rounded-full">{t('menuStatusUnpublished')}</span>
          )}
        </div>
        {todayMenu ? (
          <>
            <div className="space-y-1 mb-3">
              {todayMenu.items.map(item => (
                <div key={item.id} className="flex justify-between text-xs text-stone-500">
                  <span>{item.name}</span>
                  <span className="text-orange-500 font-medium">{money(item.price)}</span>
                </div>
              ))}
            </div>
            {restaurant?.slug && (
              <Link
                href={`/takeaway/${restaurant.slug}`}
                target="_blank"
                className="flex items-center gap-1.5 text-xs text-orange-500 font-medium"
              >
                <ExternalLink size={12} /> {t('viewCustomerPage')}
              </Link>
            )}
          </>
        ) : (
          <Link
            href="/takeaway/dashboard/menu"
            className="block w-full bg-orange-500 text-white text-sm font-bold rounded-full py-2.5 text-center"
          >
            {t('publishMenuCta')}
          </Link>
        )}
      </div>

      {/* Quick actions */}
      <Link href="/takeaway/dashboard/orders" className="flex items-center justify-between bg-white rounded-2xl border border-stone-100 p-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-orange-50 rounded-xl flex items-center justify-center">
            <Package size={18} className="text-orange-500" />
          </div>
          <div>
            <p className="text-sm font-semibold text-stone-900">{t('liveOrdersTitle')}</p>
            <p className="text-xs text-stone-400">
              {pendingCount > 0 ? t('pendingCount', { count: pendingCount }) : t('noPendingOrders')}
            </p>
          </div>
        </div>
        {pendingCount > 0 && (
          <span className="bg-orange-500 text-white text-xs font-bold px-2.5 py-0.5 rounded-full">{pendingCount}</span>
        )}
      </Link>

      {restaurant?.slug && (
        <button
          onClick={() => {
            if (navigator.share) {
              navigator.share({ url: storefrontUrl(restaurant.slug) })
            }
          }}
          className="flex items-center justify-between bg-white rounded-2xl border border-stone-100 p-4 w-full text-start"
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 bg-orange-50 rounded-xl flex items-center justify-center">
              <Share2 size={18} className="text-orange-500" />
            </div>
            <div>
              <p className="text-sm font-semibold text-stone-900">{t('shareMyLink')}</p>
              <p className="text-xs text-stone-400 truncate max-w-[180px]">
                {storefrontUrl(restaurant.slug).replace(/^https?:\/\//, '')}
              </p>
            </div>
          </div>
        </button>
      )}
    </div>
  )
}
