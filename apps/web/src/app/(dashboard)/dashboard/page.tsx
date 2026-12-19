'use client'

import { useState, useEffect } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { format } from 'date-fns'
import { CalendarDays, Users, Clock, AlertCircle, type LucideIcon } from 'lucide-react'
import { normalizeItems, api } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { isRestaurantOwner } from '@/lib/postAuthRoute'
import { useCountUp } from '@/hooks/useCountUp'
import { useInView } from '@/hooks/useInView'
import { StatusPill } from '@/components/ui/StatusPill'
import { SkeletonShimmer } from '@/components/ui/SkeletonShimmer'
import { useTranslations, useLocale } from 'next-intl'
import { appLocale } from '@/i18n/locales'
import { DATE_FNS_LOCALE_MAP } from '@/lib/dateLocales'
import type { Reservation, WaitlistEntry } from '@opendine/types'

function todayStr() {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function fmtTime(t: unknown): string {
  return String(t).slice(0, 5)
}

interface StatCardProps {
  title: string
  value: number
  sub?: string
  icon: LucideIcon
  color?: string
  trend?: { label: string; up: boolean }
  loading?: boolean
}

function StatCard({ title, value, sub, icon: Icon, color = 'var(--accent)', trend, loading }: StatCardProps) {
  const locale = useLocale()
  const [ref, inView] = useInView<HTMLDivElement>({ threshold: 0.1 })
  const [skeletonDone, setSkeletonDone] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setSkeletonDone(true), 900)
    return () => clearTimeout(t)
  }, [])

  const showSkeleton = loading || !skeletonDone
  const count = useCountUp(value, 1200, inView && !showSkeleton)

  return (
    <div
      ref={ref as React.RefObject<HTMLDivElement>}
      className="relative overflow-hidden rounded-2xl border p-5"
      style={{ background: 'var(--paper)', borderColor: 'var(--line)', borderWidth: '.5px' }}
    >
      {trend && !showSkeleton && (
        <span
          className="absolute end-4 top-4 rounded-full px-2 py-0.5 font-mono text-[11px] font-medium"
          style={
            trend.up
              ? { background: 'color-mix(in oklab, var(--green) 12%, var(--paper))', color: 'var(--green)' }
              : { background: 'color-mix(in oklab, var(--red) 12%, var(--paper))', color: 'var(--red)' }
          }
        >
          {trend.label}
        </span>
      )}

      <div
        className="mb-3.5 flex h-[34px] w-[34px] items-center justify-center rounded-[9px]"
        style={{ background: `color-mix(in oklab, ${color} 12%, var(--paper))`, color }}
      >
        <Icon size={16} strokeWidth={1.7} />
      </div>

      {showSkeleton ? (
        <>
          <SkeletonShimmer className="h-9 w-20 mb-1" />
          <SkeletonShimmer className="mt-2 h-3 w-28" />
        </>
      ) : (
        <>
          <p
            className="font-serif leading-none tracking-tight"
            style={{ fontSize: 38, letterSpacing: '-.02em', color: 'var(--ink)', fontVariantNumeric: 'tabular-nums' }}
          >
            {count.toLocaleString(locale)}
          </p>
          <p className="mt-1.5 text-[12.5px] font-medium" style={{ color: 'var(--ink-3)' }}>
            {title}
          </p>
          {sub && (
            <p className="mt-0.5 text-[11.5px]" style={{ color: 'var(--ink-3)' }}>
              {sub}
            </p>
          )}
        </>
      )}
    </div>
  )
}

interface FlashRow {
  id: string
  flash: boolean
}

export default function DashboardPage() {
  const { user } = useAuthStore()
  const t = useTranslations('dashboard')
  const locale = useLocale()
  const today = todayStr()
  const [flashRows, setFlashRows] = useState<FlashRow[]>([])

  const { data: restaurants } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
    enabled: !!user,
  })
  const restaurantId: string | undefined = restaurants?.[0]?.id
  const hasRestaurant = !!restaurantId

  const { data: stats, isLoading: statsLoading, isError: statsError } = useQuery<{
    today_total: number
    today_confirmed: number
    today_guests: number
    total_all_time: number
    confirmed_all_time: number
  }>({
    queryKey: ['stats', restaurantId],
    queryFn: () =>
      api.get(`/reservations/restaurant/${restaurantId}/stats`).then((r) => r.data),
    enabled: !!restaurantId,
  })

  const { data: todayResData, isLoading: resLoading, isError: reservationsError } = useQuery({
    queryKey: ['reservations', restaurantId, today],
    queryFn: () =>
      api
        .get(`/reservations/restaurant/${restaurantId}`, { params: { date: today, size: 100 } })
        .then((r) => r.data),
    enabled: !!restaurantId,
    refetchInterval: 30_000,
  })
  const todayRes = normalizeItems<Reservation>(todayResData)

  const { data: waitlist = [], isError: waitlistError } = useQuery<WaitlistEntry[]>({
    queryKey: ['waitlist', restaurantId],
    queryFn: () => api.get(`/waitlist/restaurant/${restaurantId}`).then((r) => r.data),
    enabled: !!restaurantId,
  })

  // Row flash on new reservations
  useEffect(() => {
    const ids = todayRes.map((r) => ({ id: r.id, flash: true }))
    if (ids.length === 0) return
    setFlashRows(ids)
    const t = setTimeout(() => setFlashRows([]), 800)
    return () => clearTimeout(t)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [todayRes.length])

  const noShows = todayRes.filter((r) => r.status === 'no_show').length
  const activeWaitlist = waitlist.filter((e) => e.status === 'waiting' || e.status === 'notified').length
  const sortedRes = [...todayRes].sort((a, b) =>
    String(a.reservation_start).localeCompare(String(b.reservation_start))
  )
  const code = appLocale(locale)
  // The literal «de» is Spanish. Other locales already shipped with it; Arabic
  // drops it so the date reads as a Gulf/MSA date. Spanish stays identical.
  const todayPattern = code === 'ar' ? 'EEEE d MMMM' : "EEEE d 'de' MMMM"
  const todayLabel = format(new Date(), todayPattern, { locale: DATE_FNS_LOCALE_MAP[code] ?? DATE_FNS_LOCALE_MAP.es })
  const hasDataError = statsError || reservationsError || waitlistError

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="font-serif text-[22px] font-medium tracking-tight" style={{ color: 'var(--ink)' }}>
          {t('title')}
        </h1>
        <p className="mt-0.5 font-mono text-[11px] capitalize" style={{ color: 'var(--ink-3)' }}>
          {todayLabel}
        </p>
      </div>

      {/* No restaurant state */}
      {!hasRestaurant && (
        <div
          className="rounded-2xl border p-10 text-center text-sm"
          style={{ background: 'var(--paper)', borderColor: 'var(--line)', borderWidth: '.5px', color: 'var(--ink-3)' }}
        >
          {/* Only an owner is offered onboarding; a manager runs someone else's restaurant. */}
          {isRestaurantOwner(user?.role) ? (
            <>
              <p className="mb-4">{t('noRestaurant')}</p>
              <Link
                href="/onboarding"
                className="inline-flex items-center rounded-[9px] px-4 py-2 text-sm font-medium text-white transition-all hover:opacity-90"
                style={{ background: 'var(--accent)' }}
              >
                {t('completeOnboarding')}
              </Link>
            </>
          ) : (
            <p>{t('noManagedRestaurant')}</p>
          )}
        </div>
      )}

      {/* Data error banner */}
      {hasDataError && (
        <div
          className="rounded-2xl border px-4 py-3 text-sm"
          style={{ background: 'color-mix(in oklab, var(--red) 8%, var(--paper))', borderColor: 'color-mix(in oklab, var(--red) 20%, var(--line))', borderWidth: '.5px', color: 'var(--red)' }}
        >
          {t('dataError')}
        </div>
      )}

      {/* Stat cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title={t('todayReservations')}
          value={stats?.today_total ?? 0}
          sub={t('confirmedCount', { n: stats?.today_confirmed ?? 0 })}
          icon={CalendarDays}
          color="var(--accent)"
          loading={statsLoading}
        />
        <StatCard
          title={t('expectedGuests')}
          value={stats?.today_guests ?? 0}
          sub={t('confirmedGuests')}
          icon={Users}
          color="var(--blue)"
          loading={statsLoading}
        />
        <StatCard
          title={t('waitlistCard')}
          value={activeWaitlist}
          sub={t('waitingAvailability')}
          icon={Clock}
          color="var(--amber)"
        />
        <StatCard
          title={t('noShowCard')}
          value={noShows}
          sub={t('noShowToday')}
          icon={AlertCircle}
          color={noShows > 0 ? 'var(--red)' : 'var(--ink-3)'}
          loading={resLoading}
        />
      </div>

      {/* Reservations table */}
      <div
        className="overflow-hidden rounded-2xl border"
        style={{ background: 'var(--paper)', borderColor: 'var(--line)', borderWidth: '.5px' }}
      >
        <div
          className="flex items-center justify-between border-b px-5 py-4"
          style={{ borderColor: 'var(--line)', borderWidth: '.5px' }}
        >
          <div>
            <p className="text-sm font-semibold" style={{ color: 'var(--ink)' }}>
              {t('todayReservationsTable')}
              {!resLoading && (
                <span className="ms-2 font-normal" style={{ color: 'var(--ink-3)' }}>
                  ({sortedRes.length})
                </span>
              )}
            </p>
          </div>
        </div>

        {resLoading ? (
          <div className="space-y-0">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="flex items-center gap-4 px-5 py-3" style={{ borderBottom: '.5px solid var(--line-2)' }}>
                <SkeletonShimmer className="h-4 w-10 shrink-0" />
                <div className="flex-1 space-y-1.5">
                  <SkeletonShimmer className="h-4 w-36" />
                  <SkeletonShimmer className="h-3 w-24" />
                </div>
                <SkeletonShimmer className="h-6 w-20 rounded-full" />
              </div>
            ))}
          </div>
        ) : sortedRes.length === 0 ? (
          <div className="flex flex-col items-center py-14 text-center">
            <CalendarDays
              size={32}
              strokeWidth={1.4}
              style={{ color: 'var(--ink-3)', opacity: 0.25, marginBottom: 14 }}
            />
            <p className="text-sm" style={{ color: 'var(--ink-3)' }}>
              {t('noReservationsToday')}
            </p>
          </div>
        ) : (
          <table className="w-full border-collapse">
            <thead>
              <tr>
                {[t('colTime'), t('colGuest'), t('colPax'), t('colTable'), t('colStatus')].map((h) => (
                  <th
                    key={h}
                    className="px-5 py-2.5 text-start text-[11px] font-medium tracking-[.08em] uppercase"
                    style={{
                      color: 'var(--ink-3)',
                      borderBottom: '.5px solid var(--line-2)',
                      background: 'color-mix(in oklab, var(--bg) 60%, var(--paper))',
                    }}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sortedRes.map((r) => {
                const guestName = (r.user as { full_name?: string } | undefined)?.full_name ?? 'Cliente'
                const guestPhone = (r.user as { phone?: string } | undefined)?.phone
                const tableName = (r.table as { name?: string } | undefined)?.name
                const isFlashing = flashRows.some((f) => f.id === r.id && f.flash)
                return (
                  <tr
                    key={r.id}
                    style={{
                      borderBottom: '.5px solid var(--line-2)',
                      animationName: isFlashing ? 'row-flash' : undefined,
                      animationDuration: '.7s',
                      animationTimingFunction: 'ease',
                      animationFillMode: 'forwards',
                    }}
                    className="transition-colors hover:[background:var(--line-2)]"
                  >
                    <td className="px-5 py-3">
                      <span className="font-mono text-[12.5px] tabular-nums" style={{ color: 'var(--ink-3)' }}>
                        {fmtTime(r.reservation_start)}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <p className="text-[13.5px] font-medium" style={{ color: 'var(--ink)' }}>
                        {guestName}
                      </p>
                      {guestPhone && (
                        <p className="text-[11.5px]" style={{ color: 'var(--ink-3)' }}>
                          {guestPhone}
                        </p>
                      )}
                    </td>
                    <td className="px-5 py-3 font-mono text-[12.5px] tabular-nums" style={{ color: 'var(--ink-3)' }}>
                      {r.party_size}
                    </td>
                    <td className="px-5 py-3 font-mono text-[12.5px]" style={{ color: 'var(--ink-3)' }}>
                      {tableName ?? '—'}
                    </td>
                    <td className="px-5 py-3">
                      <StatusPill status={r.status as Parameters<typeof StatusPill>[0]['status']} />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Historical stats */}
      {stats && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div
            className="rounded-2xl border p-5"
            style={{ background: 'var(--paper)', borderColor: 'var(--line)', borderWidth: '.5px' }}
          >
            <p className="text-[12.5px] font-medium" style={{ color: 'var(--ink-3)' }}>
              {t('totalHistoric')}
            </p>
            <p
              className="mt-1 font-serif text-[28px] font-medium leading-none tracking-tight"
              style={{ color: 'var(--ink)' }}
            >
              {stats.total_all_time.toLocaleString(locale)}
            </p>
          </div>
          <div
            className="rounded-2xl border p-5"
            style={{ background: 'var(--paper)', borderColor: 'var(--line)', borderWidth: '.5px' }}
          >
            <p className="text-[12.5px] font-medium" style={{ color: 'var(--ink-3)' }}>
              {t('confirmationRate')}
            </p>
            <p
              className="mt-1 font-serif text-[28px] font-medium leading-none tracking-tight"
              style={{ color: 'var(--ink)' }}
            >
              {stats.total_all_time > 0
                ? `${Math.round((stats.confirmed_all_time / stats.total_all_time) * 100)}%`
                : '—'}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
