'use client'

import { useQuery } from '@tanstack/react-query'
import Link from 'next/link'
import { Suspense } from 'react'
import { format, parseISO } from 'date-fns'
import { useLocale, useTranslations } from 'next-intl'
import { DATE_FNS_LOCALE_MAP } from '@/lib/dateLocales'
import { appLocale } from '@/i18n/locales'
import { CustomerShell } from '@/components/layout/CustomerShell'
import { api, getErrorMessage } from '@/lib/api'
import { PhoneBlock } from '@/components/account/PhoneBlock'
import type { Reservation } from '@opendine/types'

// Statuses with a label in the `status` catalog namespace.
const KNOWN_STATUSES = ['confirmed', 'pending', 'cancelled', 'completed', 'no_show'] as const

const STATUS_COLORS: Record<string, { bg: string; text: string }> = {
  confirmed: { bg: '#dcfce7', text: '#15803d' },
  pending: { bg: '#fef9c3', text: '#a16207' },
  cancelled: { bg: '#fee2e2', text: '#b91c1c' },
  completed: { bg: '#f5f5f4', text: '#44403c' },
  no_show: { bg: '#fee2e2', text: '#b91c1c' },
}

function StatusBadge({ status }: { status: string }) {
  const tStatus = useTranslations('status')
  const label = (KNOWN_STATUSES as readonly string[]).includes(status)
    ? tStatus(status as (typeof KNOWN_STATUSES)[number])
    : status
  const colors = STATUS_COLORS[status] ?? { bg: '#f5f5f4', text: '#44403c' }
  return (
    <span
      className="rounded-md px-2 py-0.5 text-xs font-semibold"
      style={{ background: colors.bg, color: colors.text }}
    >
      {label}
    </span>
  )
}

export default function MyBookingsPage() {
  const t = useTranslations('myBookings')
  const dateLocale = DATE_FNS_LOCALE_MAP[appLocale(useLocale())]
  const { data: reservations = [], isLoading, isError, error, refetch } = useQuery<Reservation[]>({
    queryKey: ['my-reservations-web'],
    queryFn: () => api.get('/reservations/me').then((r) => r.data),
  })

  const sorted = [...reservations].sort((a, b) => {
    const aMs = new Date(`${a.reservation_date}T${a.reservation_start.slice(0, 5)}`).getTime()
    const bMs = new Date(`${b.reservation_date}T${b.reservation_start.slice(0, 5)}`).getTime()
    return bMs - aMs
  })

  return (
    <CustomerShell>
      <h1 className="mb-6 text-2xl font-bold" style={{ color: '#1c1917' }}>
        {t('title')}
      </h1>

      <Suspense fallback={null}>
        <PhoneBlock />
      </Suspense>

      {isLoading && (
        <div className="flex justify-center py-16">
          <div
            className="h-6 w-6 animate-spin rounded-full border-2 border-t-transparent"
            style={{ borderColor: '#ea580c' }}
          />
        </div>
      )}

      {isError && (
        <div className="rounded-xl border p-6 text-center" style={{ borderColor: '#e7e5e4' }}>
          <p className="text-sm" style={{ color: '#78716c' }}>{getErrorMessage(error)}</p>
          <button
            onClick={() => refetch()}
            className="mt-3 text-sm font-medium"
            style={{ color: '#ea580c' }}
          >
            {t('retry')}
          </button>
        </div>
      )}

      {!isLoading && !isError && sorted.length === 0 && (
        <div className="rounded-xl border p-10 text-center" style={{ borderColor: '#e7e5e4', background: '#fff' }}>
          <p className="text-base font-semibold" style={{ color: '#1c1917' }}>
            {t('emptyTitle')}
          </p>
          <p className="mt-1 text-sm" style={{ color: '#78716c' }}>
            {t('emptyDesc')}
          </p>
        </div>
      )}

      {!isLoading && !isError && sorted.length > 0 && (
        <div className="flex flex-col gap-3">
          {sorted.map((r) => {
            const dateStr = format(parseISO(r.reservation_date), 'PP', { locale: dateLocale })
            const restaurantName = r.restaurant?.name ?? t('restaurantFallback')

            return (
              <Link
                key={r.id}
                href={`/my-bookings/${r.id}`}
                className="flex items-start justify-between rounded-xl border bg-white p-4 transition-shadow hover:shadow-sm"
                style={{ borderColor: '#e7e5e4' }}
              >
                <div className="me-3 min-w-0 flex-1">
                  <p className="truncate font-semibold" style={{ color: '#1c1917' }}>
                    {restaurantName}
                  </p>
                  <p className="mt-0.5 text-sm" style={{ color: '#78716c' }}>
                    {dateStr} · {r.reservation_start.slice(0, 5)} · {t('people', { count: r.party_size })}
                  </p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-2">
                  <StatusBadge status={r.status} />
                  <span className="text-xs font-medium" style={{ color: '#ea580c' }}>
                    {t('viewDetails')}
                  </span>
                </div>
              </Link>
            )
          })}
        </div>
      )}
    </CustomerShell>
  )
}
