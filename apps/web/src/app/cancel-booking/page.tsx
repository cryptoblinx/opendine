'use client'

import { useEffect, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import { AxiosError } from 'axios'
import { api, getErrorMessage } from '@/lib/api'
import { readGuestToken } from '@/lib/guestBooking'
import { APP_NAME } from '@/lib/siteUrl'

interface GuestReservation {
  id: string
  restaurant_name: string
  restaurant_slug: string
  restaurant_phone: string | null
  reservation_date: string
  reservation_start: string
  party_size: number
  status: string
  guest_name: string
  can_cancel: boolean
}

const STATUS_KEYS: Record<string, string> = {
  confirmed: 'statusConfirmed',
  pending: 'statusPending',
  cancelled: 'statusCancelled',
  completed: 'statusCompleted',
  no_show: 'statusNoShow',
}

function formatDate(dateStr: string, locale: string): string {
  return new Date(`${dateStr}T12:00:00`).toLocaleDateString(locale, {
    weekday: 'long', day: 'numeric', month: 'long',
  })
}

function isNotFound(err: unknown): boolean {
  return err instanceof AxiosError && err.response?.status === 404
}

const ERROR_BOX_STYLE = {
  background: 'color-mix(in oklab, var(--red) 8%, var(--paper))',
  border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))',
  color: 'var(--red)',
} as const

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="flex min-h-screen items-start justify-center px-5 py-10"
      style={{
        background: 'radial-gradient(ellipse at 30% 20%, color-mix(in oklab, var(--accent) 8%, transparent), transparent 55%), radial-gradient(ellipse at 75% 80%, color-mix(in oklab, var(--accent-3) 6%, transparent), transparent 50%), var(--bg)',
      }}
    >
      <div
        className="relative flex w-full max-w-[420px] flex-col overflow-hidden"
        style={{
          background: 'var(--paper)',
          borderRadius: 32,
          border: '.5px solid var(--line)',
          boxShadow: '0 2px 0 rgba(255,255,255,.7) inset, 0 40px 80px -30px rgba(0,0,0,.22), 0 8px 20px -10px rgba(0,0,0,.10)',
        }}
      >
        <div className="relative flex h-24 flex-shrink-0 items-end justify-between p-4" style={{ background: 'var(--night)' }}>
          <div
            className="absolute inset-0"
            style={{ background: 'radial-gradient(ellipse at 30% 60%, rgba(212,80,26,.35) 0%, transparent 60%), radial-gradient(ellipse at 80% 20%, rgba(244,164,88,.20) 0%, transparent 50%)' }}
          />
          <span
            className="relative rounded-full px-2.5 py-1 font-mono text-[10.5px] tracking-[.06em]"
            style={{ background: 'rgba(255,255,255,.10)', border: '.5px solid rgba(255,255,255,.14)', color: 'rgba(255,255,255,.6)' }}
          >
            {APP_NAME}
          </span>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

export default function CancelGuestReservationPage() {
  const t = useTranslations('guestCancel')
  const tBook = useTranslations('book')
  const locale = useLocale()
  const queryClient = useQueryClient()

  // The token lives in the URL fragment, which only the browser can read.
  const [token, setToken] = useState<string | null | undefined>(undefined)
  const [confirming, setConfirming] = useState(false)
  const [justCancelled, setJustCancelled] = useState(false)

  useEffect(() => {
    // A second link opened in the same tab changes only the fragment: no reload.
    function readLink() {
      setToken(readGuestToken(window.location.hash))
      setConfirming(false)
      setJustCancelled(false)
    }
    readLink()
    window.addEventListener('hashchange', readLink)
    return () => window.removeEventListener('hashchange', readLink)
  }, [])

  const { data: reservation, isLoading, error } = useQuery<GuestReservation>({
    queryKey: ['guest-reservation', token],
    queryFn: () => api.post('/reservations/guest/lookup', { token }).then(r => r.data),
    enabled: !!token,
    retry: false,
    staleTime: Infinity,
  })

  const { mutate: cancel, isPending: cancelling, error: cancelError } = useMutation({
    mutationFn: () => api.post<GuestReservation>('/reservations/guest/cancel', { token }).then(r => r.data),
    onSuccess: (data) => {
      queryClient.setQueryData(['guest-reservation', token], data)
      setConfirming(false)
      setJustCancelled(true)
    },
  })

  if (token === undefined || (token && isLoading)) {
    return (
      <Shell>
        <p className="py-6 text-center text-sm" style={{ color: 'var(--ink-3)' }}>{t('loading')}</p>
      </Shell>
    )
  }

  if (!token || (error && isNotFound(error))) {
    return (
      <Shell>
        <h1 className="mb-2 font-serif text-2xl font-medium" style={{ color: 'var(--ink)', letterSpacing: '-.02em' }}>
          {t('invalidTitle')}
        </h1>
        <p className="text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>{t('invalid')}</p>
      </Shell>
    )
  }

  if (error || !reservation) {
    return (
      <Shell>
        <div className="rounded-xl px-3.5 py-2.5 text-[13px]" style={ERROR_BOX_STYLE} role="alert">
          {getErrorMessage(error)}
        </div>
      </Shell>
    )
  }

  const isCancelled = reservation.status === 'cancelled'
  const statusKey = STATUS_KEYS[reservation.status]
  const rows = [
    { k: t('labelRestaurant'), v: reservation.restaurant_name },
    { k: t('labelDate'), v: formatDate(reservation.reservation_date, locale) },
    { k: t('labelTime'), v: reservation.reservation_start, mono: true },
    { k: t('labelPeople'), v: tBook('personCount', { count: reservation.party_size }) },
    { k: t('labelName'), v: reservation.guest_name },
    { k: t('labelStatus'), v: statusKey ? t(statusKey) : reservation.status },
  ]

  return (
    <Shell>
      <p className="mb-1 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
        {t('title')}
      </p>

      {justCancelled && (
        <div className="mb-4">
          <h1 className="mb-1 font-serif text-2xl font-medium" style={{ color: 'var(--ink)', letterSpacing: '-.02em' }}>
            {t('cancelledTitle')}
          </h1>
          <p className="text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>{t('cancelledBody')}</p>
        </div>
      )}

      <div className="mb-4 mt-3 overflow-hidden rounded-2xl" style={{ background: 'var(--bg)', border: '.5px solid var(--line)' }}>
        {rows.map(({ k, v, mono }) => (
          <div key={k} className="flex items-center justify-between gap-3 px-4 py-3" style={{ borderBottom: '.5px solid var(--line-2)' }}>
            <span className="text-[13px]" style={{ color: 'var(--ink-3)' }}>{k}</span>
            <span className="text-right text-[13.5px] font-medium" style={{ color: 'var(--ink)', fontFamily: mono ? 'var(--font-mono)' : undefined }}>
              {v}
            </span>
          </div>
        ))}
      </div>

      {isCancelled && !justCancelled && (
        <p className="mb-4 text-sm" style={{ color: 'var(--ink-3)' }}>{t('alreadyCancelled')}</p>
      )}

      {!isCancelled && !reservation.can_cancel && (
        <p className="mb-4 text-sm" style={{ color: 'var(--ink-3)' }}>{t('cannotCancel')}</p>
      )}

      {cancelError && (
        <div className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px]" style={ERROR_BOX_STYLE} role="alert">
          {getErrorMessage(cancelError)}
        </div>
      )}

      {!isCancelled && reservation.can_cancel && !confirming && (
        <button
          type="button"
          onClick={() => setConfirming(true)}
          className="flex w-full items-center justify-center rounded-[14px] py-4 text-[16px] font-semibold text-white transition-all hover:-translate-y-px"
          style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 65%, transparent)' }}
        >
          {t('cancelButton')}
        </button>
      )}

      {!isCancelled && reservation.can_cancel && confirming && (
        <div>
          <p className="mb-3 text-center text-sm font-medium" style={{ color: 'var(--ink)' }}>{t('confirmQuestion')}</p>
          <button
            type="button"
            onClick={() => cancel()}
            disabled={cancelling}
            className="flex w-full items-center justify-center gap-2 rounded-[14px] py-4 text-[16px] font-semibold text-white transition-all hover:-translate-y-px disabled:opacity-55"
            style={{ background: 'var(--red)' }}
          >
            {cancelling && <span className="h-4 w-4 rounded-full border-2 border-white/35 border-t-white" style={{ animation: 'spin .7s linear infinite' }} />}
            {cancelling ? t('cancelling') : t('confirmYes')}
          </button>
          <button
            type="button"
            onClick={() => setConfirming(false)}
            disabled={cancelling}
            className="mt-3 w-full text-center text-[13px] font-medium"
            style={{ color: 'var(--ink-3)', background: 'none', border: 0, cursor: 'pointer' }}
          >
            {t('confirmNo')}
          </button>
        </div>
      )}

      {(isCancelled || !reservation.can_cancel) && (
        <div className="flex flex-col items-center gap-2">
          {reservation.restaurant_phone && !isCancelled && (
            <a href={`tel:${reservation.restaurant_phone}`} className="text-sm font-medium" style={{ color: 'var(--accent)' }}>
              {t('callRestaurant')} · {reservation.restaurant_phone}
            </a>
          )}
          {isCancelled && (
            <a href={`/book/${reservation.restaurant_slug}`} className="text-sm font-medium" style={{ color: 'var(--accent)' }}>
              {t('bookAgain')}
            </a>
          )}
        </div>
      )}
    </Shell>
  )
}
