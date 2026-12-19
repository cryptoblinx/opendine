'use client'

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { format, parseISO } from 'date-fns'
import { useLocale, useTranslations } from 'next-intl'
import { DATE_FNS_LOCALE_MAP } from '@/lib/dateLocales'
import { appLocale } from '@/i18n/locales'
import { CustomerShell } from '@/components/layout/CustomerShell'
import { api, getErrorMessage } from '@/lib/api'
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

export default function ReservationDetailPage() {
  const { id } = useParams<{ id: string }>()
  const t = useTranslations('myBookings')
  const tStatus = useTranslations('status')
  const dateLocale = DATE_FNS_LOCALE_MAP[appLocale(useLocale())]
  const router = useRouter()
  const qc = useQueryClient()
  const [notes, setNotes] = useState('')
  const [specialRequests, setSpecialRequests] = useState('')

  const { data: reservation, isLoading, isError, error } = useQuery<Reservation>({
    queryKey: ['reservation-web', id],
    queryFn: () => api.get(`/reservations/${id}`).then((r) => r.data),
    enabled: !!id,
  })

  useEffect(() => {
    if (reservation) {
      setNotes(reservation.notes ?? '')
      setSpecialRequests(reservation.special_requests ?? '')
    }
  }, [reservation])

  const saveMutation = useMutation({
    mutationFn: () =>
      api.patch(`/reservations/${id}`, {
        notes: notes.trim() || null,
        special_requests: specialRequests.trim() || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reservation-web', id] })
      qc.invalidateQueries({ queryKey: ['my-reservations-web'] })
    },
    onError: (err) => alert(getErrorMessage(err)),
  })

  const cancelMutation = useMutation({
    mutationFn: () => api.patch(`/reservations/${id}`, { status: 'cancelled' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-reservations-web'] })
      router.replace('/my-bookings')
    },
    onError: (err) => alert(getErrorMessage(err)),
  })

  function handleCancel() {
    if (confirm(t('cancelConfirm'))) {
      cancelMutation.mutate()
    }
  }

  if (isLoading) {
    return (
      <CustomerShell>
        <div className="flex justify-center py-16">
          <div
            className="h-6 w-6 animate-spin rounded-full border-2 border-t-transparent"
            style={{ borderColor: '#ea580c' }}
          />
        </div>
      </CustomerShell>
    )
  }

  if (isError || !reservation) {
    return (
      <CustomerShell>
        <Link href="/my-bookings" className="text-sm" style={{ color: '#ea580c' }}>
          {t('back')}
        </Link>
        <p className="mt-4 text-sm" style={{ color: '#78716c' }}>
          {getErrorMessage(error) || t('loadError')}
        </p>
      </CustomerShell>
    )
  }

  const dateStr = format(parseISO(reservation.reservation_date), 'PPPP', { locale: dateLocale })
  const restaurantName = reservation.restaurant?.name ?? t('restaurantFallback')
  const tableName = reservation.table?.name
  const canEdit = reservation.status === 'confirmed' || reservation.status === 'pending'
  const canCancel = reservation.status === 'confirmed'
  const colors = STATUS_COLORS[reservation.status] ?? { bg: '#f5f5f4', text: '#44403c' }

  return (
    <CustomerShell>
      <Link href="/my-bookings" className="mb-5 block text-sm font-medium" style={{ color: '#ea580c' }}>
        {t('back')}
      </Link>

      <div className="mb-4 flex items-start justify-between gap-3">
        <h1 className="text-xl font-bold" style={{ color: '#1c1917' }}>{restaurantName}</h1>
        <span
          className="shrink-0 rounded-md px-2 py-0.5 text-xs font-semibold"
          style={{ background: colors.bg, color: colors.text }}
        >
          {(KNOWN_STATUSES as readonly string[]).includes(reservation.status)
            ? tStatus(reservation.status as (typeof KNOWN_STATUSES)[number])
            : reservation.status}
        </span>
      </div>

      <div
        className="mb-5 space-y-2 rounded-xl border p-4"
        style={{ background: '#fff7ed', borderColor: '#fed7aa' }}
      >
        <p className="text-sm capitalize" style={{ color: '#7c2d12' }}>📅 {dateStr}</p>
        <p className="text-sm" style={{ color: '#7c2d12' }}>🕐 {reservation.reservation_start.slice(0, 5)}</p>
        <p className="text-sm" style={{ color: '#7c2d12' }}>👥 {t('people', { count: reservation.party_size })}</p>
        {tableName && (
          <p className="text-sm" style={{ color: '#7c2d12' }}>🪑 {t('table', { name: tableName })}</p>
        )}
      </div>

      <div className="mb-4 space-y-1">
        <label className="block text-sm font-medium" style={{ color: '#44403c' }}>
          {t('notes')}
        </label>
        <textarea
          className="w-full rounded-xl border px-3 py-2.5 text-sm outline-none"
          style={{
            borderColor: '#e7e5e4',
            background: canEdit ? '#fafaf9' : '#f5f5f4',
            color: canEdit ? '#1c1917' : '#78716c',
            resize: 'none',
            minHeight: '80px',
          }}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          disabled={!canEdit}
          placeholder={t('notesPlaceholder')}
        />
      </div>

      <div className="mb-6 space-y-1">
        <label className="block text-sm font-medium" style={{ color: '#44403c' }}>
          {t('specialRequests')}
        </label>
        <textarea
          className="w-full rounded-xl border px-3 py-2.5 text-sm outline-none"
          style={{
            borderColor: '#e7e5e4',
            background: canEdit ? '#fafaf9' : '#f5f5f4',
            color: canEdit ? '#1c1917' : '#78716c',
            resize: 'none',
            minHeight: '80px',
          }}
          value={specialRequests}
          onChange={(e) => setSpecialRequests(e.target.value)}
          disabled={!canEdit}
          placeholder={t('specialRequestsPlaceholder')}
        />
      </div>

      <div className="flex flex-col gap-3">
        {canEdit && (
          <button
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
            className="w-full rounded-xl py-3 text-sm font-semibold text-white transition-opacity disabled:opacity-60"
            style={{ background: '#ea580c' }}
          >
            {saveMutation.isPending ? t('saving') : t('save')}
          </button>
        )}
        {canCancel && (
          <button
            onClick={handleCancel}
            disabled={cancelMutation.isPending}
            className="w-full rounded-xl border py-3 text-sm font-semibold transition-opacity disabled:opacity-60"
            style={{ borderColor: '#fca5a5', color: '#dc2626' }}
          >
            {cancelMutation.isPending ? t('cancelling') : t('cancel')}
          </button>
        )}
      </div>
    </CustomerShell>
  )
}
