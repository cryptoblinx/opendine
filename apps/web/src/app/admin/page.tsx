'use client'

import { useQuery } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import { api } from '@/lib/api'
import { Card, CardContent } from '@/components/ui/card'
import { Store, Users, CalendarDays, CheckCircle, Clock, AlertCircle } from 'lucide-react'

interface PlatformMetrics {
  total_restaurants: number
  approved_restaurants: number
  pending_restaurants: number
  total_users: number
  total_reservations: number
  confirmed_reservations: number
}

export default function AdminOverviewPage() {
  const t = useTranslations('admin')
  const locale = useLocale()
  const { data: metrics, isLoading } = useQuery<PlatformMetrics>({
    queryKey: ['admin-metrics'],
    queryFn: () => api.get('/admin/metrics').then((r) => r.data),
  })

  const metricCards = metrics ? [
    { label: t('totalRestaurantsMetric'), value: metrics.total_restaurants, icon: Store, color: 'text-blue-600' },
    { label: t('approvedMetric'), value: metrics.approved_restaurants, icon: CheckCircle, color: 'text-green-600' },
    { label: t('pendingReview'), value: metrics.pending_restaurants, icon: Clock, color: 'text-amber-600' },
    { label: t('registeredUsers'), value: metrics.total_users, icon: Users, color: 'text-purple-600' },
    { label: t('totalReservationsMetric'), value: metrics.total_reservations, icon: CalendarDays, color: 'text-indigo-600' },
    { label: t('confirmedReservationsMetric'), value: metrics.confirmed_reservations, icon: AlertCircle, color: 'text-emerald-600' },
  ] : []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('overviewTitle')}</h1>
        <p className="text-muted-foreground">{t('platformStatus')}</p>
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Card key={i}>
              <CardContent className="pt-6">
                <div className="h-8 w-16 animate-pulse rounded bg-muted" />
                <div className="mt-2 h-4 w-32 animate-pulse rounded bg-muted" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : metricCards.length ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {metricCards.map(({ label, value, icon: Icon, color }) => (
            <Card key={label}>
              <CardContent className="flex items-start gap-4 pt-6">
                <Icon className={`h-8 w-8 shrink-0 ${color}`} />
                <div>
                  <p className="text-3xl font-bold tabular-nums">{value.toLocaleString(locale)}</p>
                  <p className="mt-0.5 text-sm text-muted-foreground">{label}</p>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  )
}
