'use client'

import { useState } from 'react'
import { useTranslations } from 'next-intl'
import { StatsCard } from '@/components/takeaway/StatsCard'
import { RevenueChart } from '@/components/takeaway/RevenueChart'
import { useTakeawayStats } from '@/hooks/useTakeawayStats'
import { useMoneyFormatter, useTakeawayCurrency } from '@/hooks/useMoney'

type Period = 'today' | 'week' | 'month'

function getPeriodDates(period: Period): { from: string; to: string } {
  const today = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  const fmt = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`

  if (period === 'today') return { from: fmt(today), to: fmt(today) }
  if (period === 'week') {
    const start = new Date(today)
    start.setDate(today.getDate() - 6)
    return { from: fmt(start), to: fmt(today) }
  }
  const start = new Date(today)
  start.setDate(today.getDate() - 29)
  return { from: fmt(start), to: fmt(today) }
}

export default function EstadisticasPage() {
  const t = useTranslations('takeawayStats')
  const tCommon = useTranslations('common')
  const money = useMoneyFormatter(useTakeawayCurrency())
  const [period, setPeriod] = useState<Period>('week')
  const { from, to } = getPeriodDates(period)
  const { data: stats, isLoading } = useTakeawayStats(from, to)

  const periods: Period[] = ['today', 'week', 'month']

  return (
    <div className="p-6 max-w-2xl mx-auto">
      <h1 className="text-xl font-bold text-stone-900 mb-6">{t('statsTab')}</h1>

      <div className="flex gap-2 mb-6">
        {periods.map(p => (
          <button
            key={p}
            onClick={() => setPeriod(p)}
            className={`px-4 py-2 rounded-full text-sm font-medium transition-colors ${
              period === p
                ? 'bg-orange-500 text-white'
                : 'bg-stone-100 text-stone-600 hover:bg-stone-200'
            }`}
          >
            {t(`period.${p}` as const)}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="text-center text-stone-400 py-12 text-sm">{tCommon('loading')}</div>
      ) : !stats || stats.order_count === 0 ? (
        <div className="text-center text-stone-400 py-12 text-sm">{t('noOrders')}</div>
      ) : (
        <>
          <div className="grid grid-cols-3 gap-3 mb-8">
            <StatsCard label={t('cards.orders')} value={String(stats.order_count)} />
            <StatsCard label={t('cards.revenue')} value={money(stats.revenue)} />
            <StatsCard label={t('cards.avgTicket')} value={money(stats.avg_ticket)} />
          </div>

          {stats.daily_revenue.length > 1 && (
            <div className="bg-white rounded-2xl border border-stone-100 shadow-sm p-5 mb-6">
              <p className="text-sm font-semibold text-stone-700 mb-4">{t('revenueChart')}</p>
              <RevenueChart data={stats.daily_revenue} height={140} />
            </div>
          )}

          {stats.top_dishes.length > 0 && (
            <div className="bg-white rounded-2xl border border-stone-100 shadow-sm p-5">
              <p className="text-sm font-semibold text-stone-700 mb-4">{t('topDishes')}</p>
              <div className="flex flex-col gap-2">
                {stats.top_dishes.map((dish, i) => (
                  <div key={i} className="flex items-center gap-3">
                    <span className="text-stone-400 text-xs w-4">{i + 1}</span>
                    <div className="flex-1">
                      <div className="flex justify-between mb-0.5">
                        <span className="text-sm text-stone-800">{dish.name}</span>
                        <span className="text-xs text-stone-400">{t('topDishCount', { count: dish.count })}</span>
                      </div>
                      <div className="h-1.5 bg-stone-100 rounded-full">
                        <div
                          className="h-1.5 bg-orange-400 rounded-full"
                          style={{ width: `${dish.pct}%` }}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
