'use client'

import { useState, useEffect } from 'react'
import { useParams } from 'next/navigation'
import Image from 'next/image'
import Link from 'next/link'
import { useQuery, useMutation } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import { api, getErrorMessage, isApiRefusal } from '@/lib/api'
import { loginErrorKey } from '@/lib/loginError'
import { shouldOfferPhoneVerification } from '@/lib/phoneVerification'
import {
  buildGuestBookingBody,
  guestDoneMessageKey,
  validateGuestForm,
  type GuestFormErrors,
} from '@/lib/guestBooking'
import { today } from '@/lib/restaurantToday'
import { dinerZoneOptions, ZONE_LABEL_KEY, type DinerZone } from '@/lib/dinerZones'
import { APP_NAME, PRIVACY_URL, TERMS_URL } from '@/lib/siteUrl'
import { LOCALE_OPTIONS } from '@/i18n/locales'
import { UtensilsCrossed } from 'lucide-react'
import { readLocaleCookie, switchWidgetLanguage, widgetLocaleToSet } from '@/lib/widgetLocale'
import { useAuthStore } from '@/store/auth'
import { Confetti } from '@/components/ui/Confetti'
import { PhoneVerification } from '@/components/account/PhoneVerification'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { SkeletonShimmer } from '@/components/ui/SkeletonShimmer'
import type { PublicRestaurant, AvailabilityResponse, Review, User } from '@opendine/types'

type Step = 'select' | 'auth' | 'confirm' | 'done'

const PARTY_SIZES = [1, 2, 3, 4, 5, 6, 7, 8]
const STEP_ORDER: Step[] = ['select', 'auth', 'confirm', 'done']

function addDays(dateStr: string, n: number): string {
  const d = new Date(`${dateStr}T12:00:00`)
  d.setDate(d.getDate() + n)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function formatDate(dateStr: string, locale: string): string {
  return new Date(dateStr + 'T12:00:00').toLocaleDateString(locale, {
    weekday: 'long', day: 'numeric', month: 'long',
  })
}

const HEADER_CELLS = 18
const HEADER_STATES_INIT = Array.from({ length: HEADER_CELLS }, (_, i) =>
  i % 7 === 0 ? 'sat' : i % 5 === 0 ? 'res' : 'free'
) as ('free' | 'sat' | 'res')[]

function HeaderGrid() {
  const [cells, setCells] = useState(HEADER_STATES_INIT)

  useEffect(() => {
    const id = setInterval(() => {
      const i = Math.floor(Math.random() * HEADER_CELLS)
      setCells(prev => {
        const next = [...prev]
        const cycle: ('free' | 'sat' | 'res')[] = ['free', 'sat', 'res']
        next[i] = cycle[(cycle.indexOf(next[i]) + 1) % cycle.length]
        return next
      })
    }, 1600)
    return () => clearInterval(id)
  }, [])

  return (
    <div
      className="pointer-events-none absolute inset-0 opacity-25"
      style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gridTemplateRows: 'repeat(3, 1fr)', gap: 5, padding: '20px 16px' }}
    >
      {cells.map((s, i) => (
        <div
          key={i}
          className="rounded-[6px] transition-all duration-500"
          style={
            s === 'sat'
              ? { background: 'color-mix(in oklab, var(--accent) 25%, transparent)', border: '.5px solid color-mix(in oklab, var(--accent) 40%, transparent)' }
              : s === 'res'
              ? { background: 'color-mix(in oklab, var(--accent-2) 20%, transparent)', border: '.5px solid color-mix(in oklab, var(--accent-2) 35%, transparent)' }
              : { background: 'rgba(255,255,255,.06)', border: '.5px solid rgba(255,255,255,.08)' }
          }
        />
      ))}
    </div>
  )
}

export default function BookingWidgetPage() {
  const params = useParams()
  const slug = params.slug as string
  const { user } = useAuthStore()
  const t = useTranslations('book')
  const tZones = useTranslations('tables')
  const tAuth = useTranslations('auth')
  const tPhone = useTranslations('phoneVerification')
  const locale = useLocale()

  const [partySize, setPartySize] = useState(2)
  // Terrace, inside...: null is "no preference". Asked only if the restaurant offers it.
  const [zone, setZone] = useState<DinerZone | null>(null)
  // Null until the diner picks a day: until then the selection follows the
  // restaurant's own "today", which needs its time zone from the API.
  const [pickedDate, setSelectedDate] = useState<string | null>(null)
  const [selectedSlot, setSelectedSlot] = useState<string | null>(null)
  const [notes, setNotes] = useState('')
  const [step, setStep] = useState<Step>('select')
  const [bookingError, setBookingError] = useState('')
  // A network or server failure can be retried; a refusal from the API can't.
  const [canRetryBooking, setCanRetryBooking] = useState(false)
  const [showConfetti, setShowConfetti] = useState(false)

  // Not logged in: the guest form is the default; "Already have an account?" switches to the account forms.
  const [authView, setAuthView] = useState<'guest' | 'account'>('guest')
  const [guestName, setGuestName] = useState('')
  const [guestPhone, setGuestPhone] = useState('')
  const [guestEmail, setGuestEmail] = useState('')
  const [guestPrivacy, setGuestPrivacy] = useState(false)
  const [guestErrors, setGuestErrors] = useState<GuestFormErrors>({})

  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authName, setAuthName] = useState('')
  const [authPhone, setAuthPhone] = useState('')
  const [authError, setAuthError] = useState('')
  const [authLoading, setAuthLoading] = useState(false)
  // Set only by an inline signup the API texted a code for (phone_code_sent).
  const [phoneToVerify, setPhoneToVerify] = useState<User | null>(null)

  const [completedReservation, setCompletedReservation] = useState<{ date: string; time: string; party: number; guest: { hasEmail: boolean } | null } | null>(null)

  const { data: restaurant, isLoading: loadingRestaurant, isError, error: restaurantError, refetch: retryRestaurant } = useQuery<PublicRestaurant>({
    queryKey: ['widget-restaurant', slug],
    queryFn: () => api.get(`/restaurants/slug/${slug}`).then(r => r.data),
    retry: false,
  })

  // Without a timezone, today() falls back to the browser's own day.
  const restaurantToday = today(restaurant?.timezone)
  const selectedDate = pickedDate ?? restaurantToday

  // Dubai widgets open in the restaurant's language (English or Arabic) unless
  // the diner already chose one; Spanish restaurants are never touched.
  const slotLabel = (time: string) => time
  const legalLink = (url: string | null) => {
    const LegalLink = (chunks: React.ReactNode) =>
      url ? (
        <a href={url} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent)', textDecoration: 'underline' }}>{chunks}</a>
      ) : (
        <>{chunks}</>
      )
    return LegalLink
  }
  useEffect(() => {
    const urlLocale = new URLSearchParams(window.location.search).get('lang')
    const next = widgetLocaleToSet(restaurant, readLocaleCookie(document.cookie), urlLocale)
    if (next && next !== locale) switchWidgetLanguage(next)
  }, [restaurant, locale])

  const { data: reviews = [] } = useQuery<Review[]>({
    queryKey: ['widget-reviews', restaurant?.id],
    queryFn: () => api.get(`/restaurants/${restaurant!.id}/reviews`).then(r => r.data),
    enabled: !!restaurant?.id,
  })

  const { data: availability, isFetching: loadingSlots, isError: availabilityError } = useQuery<AvailabilityResponse>({
    queryKey: ['widget-availability', restaurant?.id, selectedDate, partySize, zone],
    queryFn: () =>
      api.get('/availability', {
        params: { restaurant_id: restaurant!.id, date: selectedDate, party_size: partySize, ...(zone ? { zone } : {}) },
      }).then(r => r.data),
    enabled: !!restaurant?.id,
  })

  const availableSlots = (availability?.slots ?? []).filter(s => s.available)

  useEffect(() => { setSelectedSlot(null) }, [selectedDate, partySize, zone])

  // Zones with a table for this group, from the last availability answer: kept
  // while the next one loads, so the buttons do not jump.
  const [offeredZones, setOfferedZones] = useState<string[]>([])
  useEffect(() => {
    if (!availability) return
    const zones = availability.zones ?? []
    setOfferedZones(zones)
    // Picked terrace, then changed to a group the terrace cannot seat.
    if (zone && !zones.includes(zone)) setZone(null)
  }, [availability, zone])
  const zoneOptions = dinerZoneOptions({ diner_zone_choice: restaurant?.diner_zone_choice, diner_zones: offeredZones })

  const guestForm = { name: guestName, phone: guestPhone, email: guestEmail, privacyAccepted: guestPrivacy }

  const { mutate: createReservation, isPending: creating } = useMutation({
    mutationFn: async () => {
      if (user) {
        await api.post('/reservations', {
          restaurant_id: restaurant!.id,
          party_size: partySize,
          reservation_date: selectedDate,
          reservation_start: selectedSlot,
          notes: notes || undefined,
          source: 'web',
          ...(zone ? { zone } : {}),
        })
        return { guest: null }
      }
      const { data } = await api.post<{ has_email: boolean }>('/reservations/guest', buildGuestBookingBody({
        restaurantId: restaurant!.id,
        partySize,
        date: selectedDate,
        time: selectedSlot!,
        notes,
        form: guestForm,
        locale,
        zone,
      }))
      return { guest: { hasEmail: data.has_email === true } }
    },
    onMutate: () => { setBookingError(''); setCanRetryBooking(false) },
    onSuccess: ({ guest }) => {
      setCompletedReservation({ date: selectedDate, time: selectedSlot!, party: partySize, guest })
      setStep('done')
      setShowConfetti(true)
    },
    onError: (err) => {
      const refused = isApiRefusal(err)
      setBookingError(refused ? getErrorMessage(err) : t('bookingFailed'))
      setCanRetryBooking(!refused)
    },
  })

  function handleGuestSubmit(e: React.FormEvent) {
    e.preventDefault()
    const errors = validateGuestForm(guestForm)
    setGuestErrors(errors)
    if (Object.keys(errors).length === 0) setStep('confirm')
  }

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault()
    setAuthError('')
    setAuthLoading(true)
    try {
      const endpoint = authMode === 'login' ? '/auth/login' : '/auth/register'
      const body = authMode === 'login'
        ? { email: authEmail, password: authPassword }
        : { email: authEmail, password: authPassword, full_name: authName, phone: authPhone, role: 'diner' }
      const { data } = await api.post(endpoint, body)
      useAuthStore.getState().setAuth(data.user)
      if (shouldOfferPhoneVerification(authMode, data.phone_code_sent)) setPhoneToVerify(data.user)
      setStep('confirm')
    } catch (err) {
      const key = authMode === 'login' ? loginErrorKey(err) : null
      setAuthError(key ? tAuth(key) : getErrorMessage(err))
    } finally {
      setAuthLoading(false)
    }
  }

  function handleSlotSelect(time: string) {
    setBookingError('')
    setSelectedSlot(time)
    if (user) {
      setStep('confirm')
    } else {
      setStep('auth')
    }
  }

  const stepIndex = STEP_ORDER.indexOf(step)
  const effectiveStepIndex = user ? Math.max(0, stepIndex === 1 ? 1 : stepIndex) : stepIndex

  if (loadingRestaurant) {
    return (
      <div
        className="flex min-h-screen items-start justify-center px-5 py-10"
        style={{ background: 'var(--bg)' }}
      >
        <div
          className="w-full max-w-[420px] overflow-hidden rounded-[32px]"
          style={{ background: 'var(--paper)', border: '.5px solid var(--line)', minHeight: 700 }}
        >
          <div className="h-40 flex-shrink-0" style={{ background: 'var(--night)' }} />
          <div className="space-y-3 p-5">
            <SkeletonShimmer className="h-4 w-32" />
            <SkeletonShimmer className="h-8 w-48" />
            <SkeletonShimmer className="h-3 w-24" />
          </div>
        </div>
      </div>
    )
  }

  // Only a 404 means the link is wrong; anything else (no network, a server
  // error) is worth another try.
  const restaurantMissing = (restaurantError as { response?: { status?: number } } | null)?.response?.status === 404
  if (isError && !restaurantMissing) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center" style={{ background: 'var(--bg)' }}>
        <p className="font-serif text-2xl" style={{ color: 'var(--ink-3)' }}>{t('loadFailed')}</p>
        <p className="text-sm" style={{ color: 'var(--ink-3)' }}>{t('loadFailedSub')}</p>
        <button
          type="button"
          onClick={() => { void retryRestaurant() }}
          className="mt-2 rounded-[14px] px-6 py-3 text-[15px] font-semibold text-white transition-all hover:-translate-y-px"
          style={{ background: 'var(--accent)' }}
        >
          {t('retry')}
        </button>
      </div>
    )
  }

  if (isError || !restaurant) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center" style={{ background: 'var(--bg)' }}>
        <p className="font-serif text-2xl" style={{ color: 'var(--ink-3)' }}>{t('notFound')}</p>
        <p className="text-sm" style={{ color: 'var(--ink-3)' }}>{t('notFoundSub')}</p>
      </div>
    )
  }

  const avgRating = reviews.length > 0
    ? (reviews.reduce((s, r) => s + r.rating, 0) / reviews.length).toFixed(1)
    : null

  return (
    <div
      className="flex min-h-screen items-start justify-center px-5 py-10 sm:py-10"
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
          minHeight: 700,
        }}
      >
        <Confetti active={showConfetti} count={40} />

        {/* Night header */}
        <div className="relative h-40 flex-shrink-0 overflow-hidden" style={{ background: 'var(--night)' }}>
          <div
            className="absolute inset-0"
            style={{ background: 'radial-gradient(ellipse at 30% 60%, rgba(212,80,26,.35) 0%, transparent 60%), radial-gradient(ellipse at 80% 20%, rgba(244,164,88,.20) 0%, transparent 50%)' }}
          />
          <HeaderGrid />

          <div className="absolute inset-0 z-[2] flex flex-col justify-between p-4">
            <div className="flex items-center justify-between">
              {restaurant.cover_image_url ? (
                <Image
                  src={restaurant.cover_image_url}
                  alt={restaurant.name}
                  width={32}
                  height={32}
                  unoptimized
                  className="h-8 w-8 rounded-lg object-cover"
                />
              ) : (
                <div className="flex h-8 w-8 items-center justify-center rounded-lg" style={{ background: 'rgba(255,255,255,.12)' }}>
                  <UtensilsCrossed className="h-4 w-4 text-white" aria-hidden="true" />
                </div>
              )}
              <span
                className="rounded-full px-2.5 py-1 font-mono text-[10.5px] tracking-[.06em]"
                style={{ background: 'rgba(255,255,255,.10)', border: '.5px solid rgba(255,255,255,.14)', color: 'rgba(255,255,255,.6)' }}
              >
                {APP_NAME}
              </span>
            </div>

            <div>
              <h1 className="font-serif text-[22px] font-medium leading-tight text-white" style={{ letterSpacing: '-.02em' }}>
                {restaurant.name}
              </h1>
              {(
                <div className="mt-1 flex flex-wrap gap-1.5" role="group" aria-label="Language">
                  {LOCALE_OPTIONS.map(({ code, label }) => (
                    <button
                      key={code}
                      type="button"
                      onClick={() => switchWidgetLanguage(code)}
                      aria-pressed={locale === code}
                      className="rounded-full px-2 py-0.5 text-[11px]"
                      style={{ color: 'white', background: locale === code ? 'rgba(255,255,255,.22)' : 'transparent' }}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              )}
              <div className="mt-1 flex gap-2.5">
                <span className="font-mono text-[10.5px]" style={{ color: 'rgba(255,255,255,.5)' }}>
                  {restaurant.city}
                </span>
                <span className="font-mono text-[10.5px]" style={{ color: 'rgba(255,255,255,.5)' }}>
                  {'$'.repeat(Math.min(Math.max(restaurant.price_range ?? 0, 0), 4))}
                </span>
                {avgRating && (
                  <span className="font-mono text-[10.5px]" style={{ color: 'rgba(255,255,255,.5)' }}>
                    ★ {avgRating}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Progress dots */}
        {step !== 'done' && (
          <div className="flex gap-1 px-4 pt-3.5">
            {(['select', ...(user ? [] : ['auth']), 'confirm'] as Step[]).map((s) => {
              const isActive = s === step
              const isDone = STEP_ORDER.indexOf(s) < STEP_ORDER.indexOf(step)
              return (
                <div
                  key={s}
                  className="h-[3px] flex-1 rounded-sm transition-all duration-300"
                  style={{ background: isDone ? 'var(--green)' : isActive ? 'var(--accent)' : 'var(--line)' }}
                />
              )
            })}
          </div>
        )}

        {/* Step track */}
        <div className="relative flex-1 overflow-hidden">
          <div
            className="flex h-full"
            style={{
              transform: `translateX(-${effectiveStepIndex * 100}%)`,
              transition: 'transform .42s cubic-bezier(.2,.8,.2,1)',
              willChange: 'transform',
            }}
          >
            {/* ── SELECT ── */}
            <div className="h-full min-w-full overflow-y-auto p-4 pb-28">
              <p className="mb-2.5 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                {t('partyLabel')}
              </p>

              {/* Party grid */}
              <div className="mb-5 grid grid-cols-4 gap-2">
                {PARTY_SIZES.map(n => (
                  <button
                    key={n}
                    onClick={() => setPartySize(n)}
                    className="flex aspect-square items-center justify-center rounded-[14px] font-serif text-[17px] font-semibold transition-all duration-200"
                    style={
                      partySize === n
                        ? {
                            background: 'var(--accent)',
                            border: '.5px solid var(--accent)',
                            color: '#fff',
                            transform: 'scale(1.05)',
                            boxShadow: '0 6px 18px -8px color-mix(in oklab, var(--accent) 60%, transparent)',
                            letterSpacing: '-.02em',
                          }
                        : {
                            background: 'var(--bg)',
                            border: '.5px solid var(--line)',
                            color: 'var(--ink-2)',
                            letterSpacing: '-.02em',
                          }
                    }
                  >
                    {n}
                  </button>
                ))}
              </div>

              {zoneOptions.length > 0 && (
                <>
                  <p className="mb-2.5 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                    {t('zoneQuestion')}
                  </p>
                  <div className="mb-5 flex flex-wrap gap-2" role="radiogroup" aria-label={t('zoneQuestion')}>
                    {[null, ...zoneOptions].map(z => {
                      const chosen = zone === z
                      return (
                        <button
                          key={z ?? 'any'}
                          type="button"
                          role="radio"
                          aria-checked={chosen}
                          onClick={() => setZone(z)}
                          className="rounded-full px-4 py-2 text-[13px] font-medium transition-all duration-200"
                          style={
                            chosen
                              ? { background: 'var(--accent)', border: '.5px solid var(--accent)', color: '#fff' }
                              : { background: 'var(--bg)', border: '.5px solid var(--line)', color: 'var(--ink-2)' }
                          }
                        >
                          {z ? tZones(ZONE_LABEL_KEY[z]) : t('zoneAny')}
                        </button>
                      )
                    })}
                  </div>
                </>
              )}

              <p className="mb-2.5 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                {t('dayLabel')}
              </p>

              {/* Date strip */}
              <div className="mb-5 flex gap-2 overflow-x-auto pb-1" style={{ scrollbarWidth: 'none' }}>
                {Array.from({ length: 14 }, (_, i) => addDays(restaurantToday, i)).map(d => {
                  const date = new Date(d + 'T12:00:00')
                  const diffDays = Math.round((date.getTime() - new Date(restaurantToday + 'T12:00:00').getTime()) / 86400000)
                  const wd = diffDays === 0 ? t('today') : diffDays === 1 ? t('tomorrow') : date.toLocaleDateString(locale, { weekday: 'short' }).slice(0, 3).toUpperCase()
                  const dd = date.getDate()
                  const isOn = selectedDate === d
                  return (
                    <button
                      key={d}
                      onClick={() => setSelectedDate(d)}
                      className="flex min-w-[56px] flex-shrink-0 flex-col items-center rounded-xl px-2 py-2.5 text-center transition-all duration-200"
                      style={
                        isOn
                          ? { background: 'var(--accent)', border: '.5px solid var(--accent)', transform: 'scale(1.04)' }
                          : { background: 'var(--bg)', border: '.5px solid var(--line)' }
                      }
                    >
                      <span className="font-mono text-[10px] uppercase tracking-[.08em]" style={{ color: isOn ? 'rgba(255,255,255,.85)' : 'var(--ink-3)' }}>
                        {wd}
                      </span>
                      <span className="mt-0.5 font-serif text-[17px] font-semibold leading-tight" style={{ letterSpacing: '-.02em', color: isOn ? '#fff' : 'var(--ink)' }}>
                        {dd}
                      </span>
                    </button>
                  )
                })}
              </div>

              <p className="mb-2 font-mono text-[10px] uppercase tracking-[.14em]" style={{ color: 'var(--ink-3)' }}>
                {t('slotsLabel')}
              </p>

              {/* Slot grid */}
              {loadingSlots ? (
                <div className="flex items-center justify-center gap-2 py-6 text-sm" style={{ color: 'var(--ink-3)' }}>
                  <span className="h-4 w-4 rounded-full border-2 border-t-transparent" style={{ borderColor: 'var(--line)', borderTopColor: 'var(--accent)', animation: 'spin .7s linear infinite' }} />
                  {t('checkingAvailability')}
                </div>
              ) : availabilityError ? (
                <p className="py-6 text-center text-sm" style={{ color: 'var(--red)' }}>
                  {t('availabilityError')}
                </p>
              ) : availableSlots.length === 0 ? (
                <p className="py-6 text-center text-sm" style={{ color: 'var(--ink-3)' }}>
                  {t('noSlots')}
                </p>
              ) : (
                <div className="grid grid-cols-4 gap-2">
                  {availableSlots.map(slot => (
                    <button
                      key={slot.time}
                      onClick={() => handleSlotSelect(slot.time)}
                      className="relative overflow-hidden rounded-xl py-2.5 text-center font-mono text-[14px] font-medium transition-all duration-200"
                      style={
                        selectedSlot === slot.time
                          ? {
                              background: 'var(--accent)',
                              border: '.5px solid var(--accent)',
                              color: '#fff',
                              transform: 'scale(.97)',
                              boxShadow: '0 4px 14px -6px color-mix(in oklab, var(--accent) 55%, transparent)',
                            }
                          : {
                              background: 'var(--bg)',
                              border: '.5px solid var(--line)',
                              color: 'var(--ink-2)',
                            }
                      }
                    >
                      {slotLabel(slot.time)}
                    </button>
                  ))}
                </div>
              )}

              {/* Reviews strip */}
              {reviews.length > 0 && (
                <div className="mt-6 space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="font-mono text-[10px] uppercase tracking-[.14em]" style={{ color: 'var(--ink-3)' }}>
                      {t('reviewsLabel')}
                    </p>
                    {avgRating && (
                      <div className="flex items-center gap-1">
                        <span style={{ color: 'var(--accent-2)', fontSize: 12 }}>★</span>
                        <span className="font-semibold text-sm" style={{ color: 'var(--ink)' }}>{avgRating}</span>
                        <span className="text-xs" style={{ color: 'var(--ink-3)' }}>({reviews.length})</span>
                      </div>
                    )}
                  </div>
                  {reviews.slice(0, 3).map(review => (
                    <div
                      key={review.id}
                      className="rounded-xl p-3.5"
                      style={{ background: 'var(--bg)', border: '.5px solid var(--line)' }}
                    >
                      <div className="mb-1 flex items-center gap-1">
                        {Array.from({ length: 5 }, (_, i) => (
                          <span key={i} className="text-[11px]" style={{ color: i < review.rating ? 'var(--accent-2)' : 'var(--line)' }}>★</span>
                        ))}
                        <span className="ms-1 text-[10px]" style={{ color: 'var(--ink-3)' }}>
                          {new Date(review.created_at).toLocaleDateString(locale, { month: 'short', year: 'numeric' })}
                        </span>
                      </div>
                      {review.comment && (
                        <p className="line-clamp-2 text-xs leading-relaxed" style={{ color: 'var(--ink-2)' }}>{review.comment}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* ── AUTH ── (only shown when not logged in) */}
            {!user && (
              <div className="h-full min-w-full overflow-y-auto p-4 pb-28">
                {authView === 'guest' ? (
                  <>
                    <p className="mb-1 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                      {t('guestTitle')}
                    </p>
                    <p className="mb-5 text-sm" style={{ color: 'var(--ink-3)' }}>
                      {t('personCount', { count: partySize })} · {slotLabel(selectedSlot!)} · {formatDate(selectedDate, locale)}
                    </p>

                    <form onSubmit={handleGuestSubmit} noValidate>
                      <FloatingInput label={t('guestLabelName')} type="text" autoComplete="name" value={guestName} onChange={e => setGuestName(e.target.value)} />
                      {guestErrors.name && <p role="alert" className="-mt-2 mb-4 text-xs" style={{ color: 'var(--red)' }}>{t(guestErrors.name)}</p>}
                      <FloatingInput label={t('guestLabelPhone')} type="tel" autoComplete="tel" value={guestPhone} onChange={e => setGuestPhone(e.target.value)} />
                      {guestErrors.phone && <p role="alert" className="-mt-2 mb-1 text-xs" style={{ color: 'var(--red)' }}>{t(guestErrors.phone)}</p>}
                      <p className="-mt-2 mb-4 text-xs" style={{ color: 'var(--ink-3)' }}>{tPhone('phoneHint')}</p>
                      <FloatingInput label={t('guestLabelEmail')} type="email" autoComplete="email" value={guestEmail} onChange={e => setGuestEmail(e.target.value)} />
                      {guestErrors.email && <p role="alert" className="-mt-2 mb-4 text-xs" style={{ color: 'var(--red)' }}>{t(guestErrors.email)}</p>}

                      <label className="mb-1 flex items-start gap-2.5 text-[13px] leading-snug" style={{ color: 'var(--ink-2)' }}>
                        <input
                          type="checkbox"
                          checked={guestPrivacy}
                          onChange={e => setGuestPrivacy(e.target.checked)}
                          className="mt-0.5 h-4 w-4 flex-shrink-0"
                          style={{ accentColor: 'var(--accent)' }}
                        />
                        <span>
                          {t.rich('guestPrivacy', {
                            privacy: legalLink(PRIVACY_URL),
                          })}
                        </span>
                      </label>
                      {guestErrors.privacy && <p role="alert" className="mb-1 text-xs" style={{ color: 'var(--red)' }}>{t(guestErrors.privacy)}</p>}

                      <button
                        type="submit"
                        className="mt-4 flex w-full items-center justify-center gap-2 rounded-[14px] py-4 text-[16px] font-semibold text-white transition-all hover:-translate-y-px"
                        style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 65%, transparent)' }}
                      >
                        {t('guestContinue')}
                      </button>
                    </form>

                    <button
                      type="button"
                      onClick={() => setAuthView('account')}
                      className="mt-4 w-full text-center text-[13px] font-medium"
                      style={{ color: 'var(--accent)', background: 'none', border: 0, cursor: 'pointer' }}
                    >
                      {t('haveAccount')}
                    </button>
                  </>
                ) : (
                  <>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                  {t('loginToBook')}
                </p>
                <p className="mb-5 text-sm" style={{ color: 'var(--ink-3)' }}>
                  {t('personCount', { count: partySize })} · {slotLabel(selectedSlot!)} · {formatDate(selectedDate, locale)}
                </p>

                {/* Auth tabs */}
                <div
                  className="mb-5 flex gap-0 rounded-xl p-0.5"
                  style={{ background: 'var(--bg)', border: '.5px solid var(--line)' }}
                >
                  {(['login', 'register'] as const).map(mode => (
                    <button
                      key={mode}
                      onClick={() => setAuthMode(mode)}
                      className="flex-1 rounded-[9px] py-2.5 text-[13.5px] font-medium transition-all duration-200"
                      style={
                        authMode === mode
                          ? { background: 'var(--paper)', color: 'var(--ink)', boxShadow: '0 1px 3px rgba(0,0,0,.08)' }
                          : { background: 'transparent', color: 'var(--ink-3)' }
                      }
                    >
                      {mode === 'login' ? t('tabLogin') : t('tabRegister')}
                    </button>
                  ))}
                </div>

                <form onSubmit={handleAuth}>
                  {authMode === 'register' && (
                    <>
                      <FloatingInput label={t('labelName')} type="text" value={authName} onChange={e => setAuthName(e.target.value)} />
                      <FloatingInput label={t('labelPhone')} type="tel" value={authPhone} onChange={e => setAuthPhone(e.target.value)} />
                      <p className="-mt-2 mb-4 text-xs" style={{ color: 'var(--ink-3)' }}>{tPhone('phoneHint')}</p>
                    </>
                  )}
                  <FloatingInput label={t('labelEmail')} type="email" value={authEmail} onChange={e => setAuthEmail(e.target.value)} />
                  <FloatingInput label={t('labelPassword')} type="password" value={authPassword} onChange={e => setAuthPassword(e.target.value)} />

                  {authError && (
                    <div
                      className="mb-3.5 rounded-xl px-3.5 py-2.5 text-[13px]"
                      style={{ background: 'color-mix(in oklab, var(--red) 8%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))', color: 'var(--red)' }}
                    >
                      {authError}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={authLoading}
                    className="flex w-full items-center justify-center gap-2 rounded-[14px] py-4 text-[16px] font-semibold text-white transition-all hover:-translate-y-px disabled:opacity-55"
                    style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 65%, transparent)' }}
                  >
                    {authLoading && <span className="h-4 w-4 rounded-full border-2 border-white/35 border-t-white" style={{ animation: 'spin .7s linear infinite' }} />}
                    {authLoading ? t('processing') : authMode === 'login' ? t('loginAndBook') : t('registerAndBook')}
                  </button>
                  {authMode === 'register' && (
                    <p className="mt-3 text-center text-[11px]" style={{ color: 'var(--ink-3)' }}>
                      {t.rich('registerConsent', {
                        terms: legalLink(TERMS_URL),
                        privacy: legalLink(PRIVACY_URL),
                      })}
                    </p>
                  )}
                </form>

                    <button
                      type="button"
                      onClick={() => setAuthView('guest')}
                      className="mt-4 w-full text-center text-[13px] font-medium"
                      style={{ color: 'var(--accent)', background: 'none', border: 0, cursor: 'pointer' }}
                    >
                      {t('bookWithoutAccount')}
                    </button>
                  </>
                )}

                <button
                  onClick={() => setStep('select')}
                  className="mt-4 w-full text-center text-xs transition-colors"
                  style={{ color: 'var(--ink-3)', background: 'none', border: 0, cursor: 'pointer' }}
                >
                  {t('changeSlot')}
                </button>
              </div>
            )}

            {/* ── CONFIRM ── */}
            <div className="h-full min-w-full overflow-y-auto p-4 pb-28">
              <p className="mb-1 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--ink-3)' }}>
                {t('confirmHeader')}
              </p>

              {/* Summary card */}
              <div
                className="mb-4 overflow-hidden rounded-2xl"
                style={{ background: 'var(--bg)', border: '.5px solid var(--line)' }}
              >
                {[
                  { k: t('summaryRestaurant'), v: restaurant.name },
                  { k: t('summaryDate'), v: formatDate(selectedDate, locale), mono: false },
                  { k: t('summaryTime'), v: selectedSlot ? slotLabel(selectedSlot) : '—', mono: true },
                  { k: t('summaryPersons'), v: `${partySize}`, mono: true },
                  ...(user
                    ? [{ k: t('summaryBookedBy'), v: user.full_name, mono: false }]
                    : guestName.trim()
                      ? [{ k: t('summaryBookedBy'), v: guestName.trim(), mono: false }]
                      : []),
                ].map(({ k, v, mono }) => (
                  <div
                    key={k}
                    className="flex items-center justify-between px-4 py-3"
                    style={{ borderBottom: '.5px solid var(--line-2)' }}
                  >
                    <span className="text-[13px]" style={{ color: 'var(--ink-3)' }}>{k}</span>
                    <span
                      className="text-[13.5px] font-medium"
                      style={{ color: 'var(--ink)', fontFamily: mono ? 'var(--font-mono)' : undefined }}
                    >
                      {v}
                    </span>
                  </div>
                ))}
              </div>

              {/* Notes */}
              <div className="relative mb-3.5">
                <textarea
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  placeholder={t('notesPlaceholder')}
                  rows={3}
                  className="w-full resize-none rounded-xl px-3.5 pb-2 pt-[18px] text-[15px] outline-none transition-all"
                  style={{ background: 'var(--bg)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                />
                <label
                  className="pointer-events-none absolute start-3.5 text-[10.5px] font-medium tracking-[.02em]"
                  style={{ top: 8, color: 'var(--accent)' }}
                >
                  {t('notesLabel')}
                </label>
              </div>

              {restaurant.cancellation_policy && (
                <p className="mb-4 text-xs leading-relaxed" style={{ color: 'var(--ink-3)' }}>
                  {restaurant.cancellation_policy}
                </p>
              )}

              {bookingError && (
                <div
                  className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px]"
                  style={{ background: 'color-mix(in oklab, var(--red) 8%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))', color: 'var(--red)' }}
                >
                  {bookingError}
                  {canRetryBooking && (
                    <button
                      type="button"
                      onClick={() => createReservation()}
                      disabled={creating}
                      className="mt-2 block font-medium underline underline-offset-2 disabled:opacity-50"
                    >
                      {t('retry')}
                    </button>
                  )}
                </div>
              )}

              <button
                onClick={() => setStep('select')}
                className="w-full text-center text-xs transition-colors"
                style={{ color: 'var(--ink-3)', background: 'none', border: 0, cursor: 'pointer' }}
              >
                {t('changeSlot')}
              </button>
            </div>

            {/* ── DONE ── */}
            <div className="h-full min-w-full overflow-y-auto p-4">
              {completedReservation && (
                <div className="flex flex-col items-center py-10 text-center">
                  <div
                    className="mb-6 flex h-16 w-16 items-center justify-center rounded-full"
                    style={{ background: 'color-mix(in oklab, var(--green) 14%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--green) 30%, var(--line))' }}
                  >
                    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="var(--green)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="5 12 10 17 19 7" style={{ strokeDasharray: 40, strokeDashoffset: 40, animation: 'draw-check .6s .3s cubic-bezier(.2,.8,.2,1) forwards' }} />
                    </svg>
                  </div>

                  <h2 className="mb-2 font-serif text-2xl font-medium" style={{ color: 'var(--ink)', letterSpacing: '-.02em' }}>
                    {t('bookingConfirmedPre')} <em style={{ fontStyle: 'italic', color: 'var(--green)' }}>{t('bookingConfirmedAccent')}</em>
                  </h2>
                  <p className="mb-6 text-sm" style={{ color: 'var(--ink-3)' }}>
                    {completedReservation.guest ? t(guestDoneMessageKey(completedReservation.guest.hasEmail)) : t('confirmationDetails')}
                  </p>

                  <div
                    className="mb-8 w-full overflow-hidden rounded-2xl"
                    style={{ background: 'var(--bg)', border: '.5px solid var(--line)' }}
                  >
                    {[
                      { k: t('summaryRestaurant'), v: restaurant.name },
                      { k: t('summaryDate'), v: formatDate(completedReservation.date, locale) },
                      { k: t('summaryTime'), v: slotLabel(completedReservation.time), mono: true },
                      { k: t('summaryPersons'), v: `${completedReservation.party}`, mono: true },
                    ].map(({ k, v, mono }) => (
                      <div key={k} className="flex items-center justify-between px-4 py-3" style={{ borderBottom: '.5px solid var(--line-2)' }}>
                        <span className="text-[13px]" style={{ color: 'var(--ink-3)' }}>{k}</span>
                        <span className="text-[13.5px] font-medium" style={{ color: 'var(--ink)', fontFamily: mono ? 'var(--font-mono)' : undefined }}>{v}</span>
                      </div>
                    ))}
                  </div>

                  {!completedReservation.guest && phoneToVerify && (
                    <div className="mb-6 w-full text-start">
                      <PhoneVerification user={phoneToVerify} startInCodeStep onDone={() => setPhoneToVerify(null)} />
                    </div>
                  )}

                  <button
                    onClick={() => { setStep('select'); setSelectedSlot(null); setNotes(''); setCompletedReservation(null); setShowConfetti(false) }}
                    className="text-sm font-medium transition-colors"
                    style={{ color: 'var(--accent)', background: 'none', border: 0, cursor: 'pointer' }}
                  >
                    {t('anotherBooking')}
                  </button>
                  {!completedReservation.guest && (
                    <Link
                      href="/my-bookings"
                      className="mt-2 block text-center text-sm font-medium"
                      style={{ color: 'var(--accent)' }}
                    >
                      {t('viewMyBookings')}
                    </Link>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Bottom CTA bar */}
        {(step === 'select' || step === 'confirm') && (
          <div
            className="absolute bottom-0 start-0 end-0 px-4 pb-5 pt-3"
            style={{ background: 'linear-gradient(0deg, var(--paper) 70%, transparent)', backdropFilter: 'blur(12px)' }}
          >
            {step === 'select' && selectedSlot && (
              <p className="mb-2 text-center font-mono text-[11px]" style={{ color: 'var(--ink-3)' }}>
                {t('personCount', { count: partySize })} · {slotLabel(selectedSlot!)} · {new Date(selectedDate + 'T12:00:00').toLocaleDateString(locale, { weekday: 'short', day: 'numeric', month: 'short' })}
              </p>
            )}
            {step === 'confirm' && (
              <button
                onClick={() => createReservation()}
                disabled={creating}
                className="flex w-full items-center justify-center gap-2 rounded-[14px] py-4 text-[16px] font-semibold text-white transition-all hover:-translate-y-px disabled:opacity-55"
                style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 65%, transparent)' }}
              >
                {creating && <span className="h-4 w-4 rounded-full border-2 border-white/35 border-t-white" style={{ animation: 'spin .7s linear infinite' }} />}
                {creating ? t('confirming') : t('confirmBooking')}
              </button>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="flex-shrink-0 py-3 text-center">
          <p className="text-xs" style={{ color: 'var(--line)' }}>
            {t('footer')}{' '}
            <span className="font-medium" style={{ color: 'color-mix(in oklab, var(--accent) 60%, var(--ink-3))' }}>{APP_NAME}</span>
          </p>
        </div>
      </div>
    </div>
  )
}
