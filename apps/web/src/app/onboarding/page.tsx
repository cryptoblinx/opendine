'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, Controller } from 'react-hook-form'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { dashboardRouteFor } from '@/lib/postAuthRoute'
import { isBlankTaxId, normalizeTaxId } from '@/lib/taxId'
import { APP_NAME } from '@/lib/siteUrl'
import type { Restaurant } from '@opendine/types'
import { useAuthStore } from '@/store/auth'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { Confetti } from '@/components/ui/Confetti'
import { toast } from '@/hooks/use-toast'
import { bookingUrl } from '@/lib/siteUrl'

interface RestaurantFormValues {
  name: string
  tax_id: string
  cuisine_type: string
  price_range: number
  address: string
  city: string
  postal_code: string
  phone?: string
  website?: string
}

interface TableRow {
  name: string
  capacity: string
  zone: string
}

const DEFAULT_HOURS = [
  { day_of_week: 0, is_closed: true },
  { day_of_week: 1, opens_at: '13:00', closes_at: '23:00', is_closed: false },
  { day_of_week: 2, opens_at: '13:00', closes_at: '23:00', is_closed: false },
  { day_of_week: 3, opens_at: '13:00', closes_at: '23:00', is_closed: false },
  { day_of_week: 4, opens_at: '13:00', closes_at: '23:30', is_closed: false },
  { day_of_week: 5, opens_at: '13:00', closes_at: '00:00', is_closed: false },
  { day_of_week: 6, opens_at: '13:00', closes_at: '23:30', is_closed: false },
]

// Values the API accepts (TableZone); labels come from the catalog.
const ZONES = ['indoor', 'terrace', 'bar', 'private', 'other']
const EMPTY_TABLE: TableRow = { name: '', capacity: '4', zone: 'indoor' }

// eslint-disable-next-line @typescript-eslint/no-unused-vars
function SelectField({ label, children, value: _value }: { label: string; children: React.ReactNode; value?: string }) {
  return (
    <div className="relative mb-3.5">
      <select
        className="w-full appearance-none rounded-xl pb-2 ps-3.5 pe-8 pt-[18px] text-[15px] outline-none transition-all duration-200"
        style={{ background: 'var(--bg)', border: '.5px solid var(--line)', color: 'var(--ink)', fontFamily: 'inherit' }}
      >
        {children}
      </select>
      <label
        className="pointer-events-none absolute start-3.5 text-[10.5px] font-medium tracking-[.02em]"
        style={{ top: 8, color: 'var(--accent)' }}
      >
        {label}
      </label>
      <svg
        className="pointer-events-none absolute end-3 top-1/2 -translate-y-1/2"
        width="12" height="12" viewBox="0 0 24 24" fill="none"
        stroke="var(--ink-3)" strokeWidth="2" strokeLinecap="round"
      >
        <polyline points="6 9 12 15 18 9"/>
      </svg>
    </div>
  )
}

export default function OnboardingPage() {
  const router = useRouter()
  const qc = useQueryClient()
  const { user, isAuthenticated } = useAuthStore()
  const t = useTranslations('onboarding')

  const [step, setStep] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [restaurantId, setRestaurantId] = useState<string | null>(null)
  const [restaurantSlug, setRestaurantSlug] = useState<string | null>(null)
  const [restaurantName, setRestaurantName] = useState('')
  const [restaurantCity, setRestaurantCity] = useState('')
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [restaurantCuisine, setRestaurantCuisine] = useState('')
  const [tables, setTables] = useState<TableRow[]>([{ ...EMPTY_TABLE }, { ...EMPTY_TABLE, name: '', capacity: '2' }])
  const [addingTables, setAddingTables] = useState(false)
  const [copied, setCopied] = useState(false)
  const [showConfetti, setShowConfetti] = useState(false)

  // The auth store reads the signed-in user from localStorage, which the server
  // has not got, so the server and the browser's first render disagreed about
  // this page and React left a dead server-rendered copy of the form on screen
  // above the live one. Rendering nothing until mounted makes the two match,
  // as the dashboard's LayoutShell does.
  const [mounted, setMounted] = useState(false)
  useEffect(() => { setMounted(true) }, [])

  const ZONE_LABELS: Record<string, string> = {
    indoor: t('zoneInterior'),
    terrace: t('zoneTerrace'),
    bar: t('zoneBar'),
    private: t('zonePrivate'),
    other: t('zoneOther'),
  }

  const { data: restaurants, isLoading } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants'],
    queryFn: () => api.get('/restaurants/me').then((r) => r.data),
    enabled: isAuthenticated(),
  })

  const hasRestaurant = Array.isArray(restaurants) && restaurants.length > 0
  // Derived to a STRING before it reaches the effect's dependencies.
  //
  // Routing by product needs the restaurant list, but putting `restaurants` in
  // the dependency array means depending on an array IDENTITY, and react-query
  // hands back a freshly parsed array on every refetch. The effect would then
  // re-fire and call router.replace again on each one. Prophylactic rather
  // than a fix for an observed failure — this query currently refetches once
  // per mount, so nothing was misbehaving — but a staleTime change or an added
  // invalidation would turn it into repeated navigations. A string compares by
  // value, so the effect fires when the destination changes and not otherwise.
  const afterOnboardingRoute = dashboardRouteFor(restaurants)

  useEffect(() => {
    if (!isAuthenticated()) { router.replace('/login'); return }
    // Same rule as login: an owner who finished onboarding as a takeaway bar
    // must not be bounced onto the reservations dashboard.
    if (hasRestaurant && step === 0) { router.replace(afterOnboardingRoute) }
  }, [isAuthenticated, hasRestaurant, step, router, afterOnboardingRoute])

  // Staff never create a restaurant here: a manager runs someone else's,
  // and the API refuses staff anyway.
  const isStaff = user?.role === 'restaurant_staff'
  useEffect(() => {
    if (isStaff) router.replace('/dashboard')
  }, [isStaff, router])

  useEffect(() => {
    if (step === 2) setShowConfetti(true)
  }, [step])

  const { control, handleSubmit, watch, register } = useForm<RestaurantFormValues>({
    defaultValues: { city: '', cuisine_type: 'mediterranean', price_range: 2 },
  })

  const watchedName = watch('name', '')
  const watchedCity = watch('city', '')

  async function onCreateRestaurant(values: RestaurantFormValues) {
    if (user?.role !== 'restaurant_admin' && user?.role !== 'platform_admin') {
      setError(t('noRestaurantRole'))
      return
    }
    try {
      setSubmitting(true)
      setError('')
      const payload = {
        ...values,
        tax_id: isBlankTaxId(values.tax_id ?? '') ? undefined : normalizeTaxId(values.tax_id ?? ''),
        price_range: Number(values.price_range),
        description: '',
      }
      const created = await api.post('/restaurants', payload).then((r) => r.data)
      await api.put(`/restaurants/${created.id}/hours`, DEFAULT_HOURS)
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      setRestaurantId(created.id)
      setRestaurantSlug(created.slug)
      setRestaurantName(created.name)
      setRestaurantCity(values.city)
      setRestaurantCuisine(values.cuisine_type)
      setStep(1)
    } catch (e) {
      setError(getErrorMessage(e))
    } finally {
      setSubmitting(false)
    }
  }

  async function onCreateTables() {
    const valid = tables.filter(tbl => tbl.name.trim() && Number(tbl.capacity) > 0)
    if (valid.length === 0) { setStep(2); return }
    try {
      setAddingTables(true)
      await Promise.all(
        valid.map(tbl =>
          api.post(`/restaurants/${restaurantId}/tables`, {
            name: tbl.name.trim(),
            capacity: Number(tbl.capacity),
            zone: tbl.zone,
          })
        )
      )
      toast({ title: t('tableCreated', { count: valid.length }) })
      setStep(2)
    } catch (e) {
      toast({ title: t('tableCreateError'), description: getErrorMessage(e), variant: 'destructive' })
    } finally {
      setAddingTables(false)
    }
  }

  function updateTable(i: number, field: keyof TableRow, value: string) {
    setTables(prev => prev.map((tbl, idx) => idx === i ? { ...tbl, [field]: value } : tbl))
  }

  const widgetUrl = restaurantSlug ? bookingUrl(restaurantSlug) : ''
  const embedCode = `<iframe src="${widgetUrl}" width="100%" height="700" frameborder="0" style="border-radius:12px"></iframe>`

  function copyEmbed() {
    navigator.clipboard.writeText(embedCode)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const progress = ((step + 1) / 3) * 100

  if (!mounted || isStaff || isLoading || (hasRestaurant && step === 0)) return null

  const previewName = restaurantName || watchedName || t('restaurantPlaceholder')
  const previewCity = restaurantCity || watchedCity || t('city')

  return (
    <div
      className="flex h-screen flex-col overflow-hidden"
      style={{ background: 'var(--bg)' }}
    >
      {/* Progress bar */}
      <div className="relative h-[3px] flex-shrink-0" style={{ background: 'var(--line-2)', zIndex: 10 }}>
        <div
          className="absolute inset-y-0 start-0 rounded-e-sm transition-all duration-700"
          style={{
            width: `${progress}%`,
            background: 'linear-gradient(90deg, var(--accent), var(--accent-2))',
          }}
        />
      </div>

      {/* Nav strip */}
      <div
        className="flex h-[52px] flex-shrink-0 items-center justify-between px-8"
        style={{ background: 'var(--paper)', borderBottom: '.5px solid var(--line)', zIndex: 9 }}
      >
        <div className="flex items-center gap-2.5">
          <div
            className="h-5 w-5 flex-shrink-0 rounded-[5px]"
            style={{ background: 'radial-gradient(ellipse at 30% 30%, var(--accent-2), var(--accent) 70%)' }}
          />
          <span className="text-[14.5px] font-semibold" style={{ color: 'var(--ink)' }}>{APP_NAME}</span>
        </div>

        {/* Step pills */}
        <div className="flex items-center gap-1.5 font-mono text-[11px]" style={{ color: 'var(--ink-3)' }}>
          <span className="me-1">{t('stepOf', { step: step + 1, total: 3 })}</span>
          <div className="flex gap-1">
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="h-1 rounded-sm transition-all duration-300"
                style={
                  i < step
                    ? { width: 20, background: 'var(--green)' }
                    : i === step
                    ? { width: 28, background: 'var(--accent)' }
                    : { width: 20, background: 'var(--line)' }
                }
              />
            ))}
          </div>
        </div>

        {step < 2 && (
          <button
            type="button"
            onClick={() => step === 0 ? router.push('/dashboard') : setStep(2)}
            className="rounded-lg px-2 py-1 text-[12.5px] transition-colors"
            style={{ color: 'var(--ink-3)', background: 'transparent', border: 0 }}
          >
            {t('skip')}
          </button>
        )}
        {step === 2 && <div className="w-16" />}
      </div>

      {/* Main content */}
      <div
        className="grid flex-1 overflow-hidden"
        style={{ gridTemplateColumns: '1fr 420px' }}
      >
        {/* Form side — horizontal slider */}
        <div className="flex flex-col overflow-hidden" style={{ background: 'var(--bg)' }}>
          {/* Sliding viewport */}
          <div className="relative flex-1 overflow-hidden">
            <div
              className="flex h-full"
              style={{ transform: `translateX(-${step * 100}%)`, transition: 'transform .45s cubic-bezier(.2,.8,.2,1)', willChange: 'transform' }}
            >
              {/* ── STEP 0 ── Restaurant info */}
              <div className="h-full min-w-full overflow-y-auto px-14 py-12" style={{ background: 'var(--bg)' }}>
                <p className="mb-3.5 flex items-center gap-2 font-mono text-[10.5px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>
                  <span className="inline-block h-px w-4" style={{ background: 'var(--accent)' }} />
                  {t('step1Mono')}
                </p>
                <h2
                  className="mb-2.5 font-serif font-medium leading-[.97]"
                  style={{ fontSize: 'clamp(28px, 3.8vw, 44px)', letterSpacing: '-.025em', color: 'var(--ink)' }}
                >
                  {t('step1HeadingPre')} <em style={{ fontStyle: 'italic', color: 'var(--accent)' }}>{t('step1HeadingAccent')}</em>
                </h2>
                <p className="mb-9 text-[15px] leading-relaxed" style={{ color: 'var(--ink-2)', maxWidth: 480 }}>
                  {t('step1Sub')}
                </p>

                <form onSubmit={handleSubmit(onCreateRestaurant)} id="step0-form">
                  <Controller
                    name="name"
                    control={control}
                    rules={{ required: true }}
                    render={({ field, fieldState }) => (
                      <FloatingInput
                        {...field}
                        label={t('restaurantName')}
                        showValid={!!field.value}
                        error={fieldState.error ? t('nameRequired') : undefined}
                      />
                    )}
                  />

                  {/* Optional and free-form. The API checks it too; this only
                      says so in the owner's language before they submit. */}
                  <Controller
                    name="tax_id"
                    control={control}
                    rules={{
                      validate: (value) => isBlankTaxId(value ?? '') || normalizeTaxId(value ?? '') !== null,
                    }}
                    render={({ field, fieldState }) => (
                      <FloatingInput
                        {...field}
                        value={field.value ?? ''}
                        label={t('taxId')}
                        autoComplete="off"
                        autoCapitalize="characters"
                        spellCheck={false}
                        aria-describedby="tax_id_hint"
                        showValid={normalizeTaxId(field.value ?? '') !== null}
                        error={
                          fieldState.error?.type === 'required'
                            ? t('required')
                            : fieldState.error
                            ? t('taxIdInvalid')
                            : undefined
                        }
                      />
                    )}
                  />
                  <p id="tax_id_hint" className="-mt-2 mb-4 text-[12.5px]" style={{ color: 'var(--ink-3)' }}>
                    {t('taxIdHint')}
                  </p>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="relative mb-3.5">
                      <select
                        {...register('cuisine_type')}
                        className="w-full appearance-none rounded-xl pb-2 ps-3.5 pe-8 pt-[18px] text-[15px] outline-none"
                        style={{ background: 'var(--bg)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                      >
                        <option value="mediterranean">{t('cuisineMediterranean')}</option>
                        <option value="spanish">{t('cuisineSpanish')}</option>
                        <option value="tapas">{t('cuisineTapas')}</option>
                        <option value="seafood">{t('cuisineSeafood')}</option>
                        <option value="modern">{t('cuisineModern')}</option>
                        <option value="italian">{t('cuisineItalian')}</option>
                        <option value="japanese">{t('cuisineJapanese')}</option>
                        <option value="other">{t('cuisineOther')}</option>
                      </select>
                      <label className="pointer-events-none absolute start-3.5 font-mono text-[10.5px] font-medium tracking-[.02em]" style={{ top: 8, color: 'var(--accent)' }}>
                        {t('cuisineType')}
                      </label>
                    </div>

                    <div className="relative mb-3.5">
                      <select
                        {...register('price_range', { valueAsNumber: true })}
                        className="w-full appearance-none rounded-xl pb-2 ps-3.5 pe-8 pt-[18px] text-[15px] outline-none"
                        style={{ background: 'var(--bg)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                      >
                        <option value={1}>{t('price1')}</option>
                        <option value={2}>{t('price2')}</option>
                        <option value={3}>{t('price3')}</option>
                        <option value={4}>{t('price4')}</option>
                      </select>
                      <label className="pointer-events-none absolute start-3.5 font-mono text-[10.5px] font-medium tracking-[.02em]" style={{ top: 8, color: 'var(--accent)' }}>
                        {t('price')}
                      </label>
                    </div>
                  </div>

                  <Controller
                    name="address"
                    control={control}
                    rules={{ required: true }}
                    render={({ field, fieldState }) => (
                      <FloatingInput
                        {...field}
                        label={t('address')}
                        error={fieldState.error ? t('addressRequired') : undefined}
                      />
                    )}
                  />

                  <div className="grid grid-cols-2 gap-3">
                    <Controller
                      name="city"
                      control={control}
                      rules={{ required: true }}
                      render={({ field, fieldState }) => (
                        <FloatingInput
                          {...field}
                          label={t('city')}
                          error={fieldState.error ? t('required') : undefined}
                        />
                      )}
                    />
                    <Controller
                      name="postal_code"
                      control={control}
                      rules={{ required: true }}
                      render={({ field, fieldState }) => (
                        <FloatingInput
                          {...field}
                          label={t('postalCode')}
                          error={fieldState.error ? t('required') : undefined}
                        />
                      )}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <Controller
                      name="phone"
                      control={control}
                      render={({ field }) => (
                        <FloatingInput {...field} label={t('phone')} type="tel" />
                      )}
                    />
                    <Controller
                      name="website"
                      control={control}
                      render={({ field }) => (
                        <FloatingInput {...field} label={t('website')} type="url" />
                      )}
                    />
                  </div>

                  {error && (
                    <div
                      className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px]"
                      style={{ background: 'color-mix(in oklab, var(--red) 8%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))', color: 'var(--red)' }}
                    >
                      {error}
                    </div>
                  )}
                </form>
              </div>

              {/* ── STEP 1 ── Tables */}
              <div className="h-full min-w-full overflow-y-auto px-14 py-12" style={{ background: 'var(--bg)' }}>
                <p className="mb-3.5 flex items-center gap-2 font-mono text-[10.5px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>
                  <span className="inline-block h-px w-4" style={{ background: 'var(--accent)' }} />
                  {t('step2Mono')}
                </p>
                <h2
                  className="mb-2.5 font-serif font-medium leading-[.97]"
                  style={{ fontSize: 'clamp(28px, 3.8vw, 44px)', letterSpacing: '-.025em', color: 'var(--ink)' }}
                >
                  {t('step2HeadingPre')} <em style={{ fontStyle: 'italic', color: 'var(--accent)' }}>{t('step2HeadingAccent')}</em>
                </h2>
                <p className="mb-6 text-[15px] leading-relaxed" style={{ color: 'var(--ink-2)', maxWidth: 480 }}>
                  {t('step2Sub')}
                </p>

                <div
                  className="mb-6 rounded-xl px-4 py-3 text-sm"
                  style={{ background: 'color-mix(in oklab, var(--amber) 8%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--amber) 25%, var(--line))', color: 'var(--amber)' }}
                >
                  {t('noTablesWarning')}
                </div>

                <div className="mb-4 space-y-2.5">
                  {/* Header row */}
                  <div className="grid grid-cols-12 gap-2 px-1">
                    {[t('colName'), t('colCapacity'), t('colZone'), ''].map((h, i) => (
                      <div
                        key={i}
                        className={`font-mono text-[10px] uppercase tracking-[.08em] ${i === 0 ? 'col-span-4' : i === 1 ? 'col-span-2' : i === 2 ? 'col-span-5' : 'col-span-1'}`}
                        style={{ color: 'var(--ink-3)' }}
                      >
                        {h}
                      </div>
                    ))}
                  </div>

                  {tables.map((tbl, i) => (
                    <div key={i} className="grid grid-cols-12 items-center gap-2">
                      <div className="col-span-4">
                        <input
                          value={tbl.name}
                          onChange={e => updateTable(i, 'name', e.target.value)}
                          placeholder={t('tablePlaceholder', { number: i + 1 })}
                          className="w-full rounded-xl px-3.5 py-2.5 text-sm outline-none transition-all"
                          style={{ background: 'var(--paper)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                        />
                      </div>
                      <div className="col-span-2">
                        <input
                          type="number"
                          min={1}
                          max={20}
                          value={tbl.capacity}
                          onChange={e => updateTable(i, 'capacity', e.target.value)}
                          className="w-full rounded-xl px-3 py-2.5 text-center text-sm outline-none font-mono"
                          style={{ background: 'var(--paper)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                        />
                      </div>
                      <div className="col-span-5">
                        <select
                          value={tbl.zone}
                          onChange={e => updateTable(i, 'zone', e.target.value)}
                          className="w-full appearance-none rounded-xl px-3 py-2.5 text-sm outline-none"
                          style={{ background: 'var(--paper)', border: '.5px solid var(--line)', color: 'var(--ink)' }}
                        >
                          {ZONES.map(z => <option key={z} value={z}>{ZONE_LABELS[z] ?? z.charAt(0).toUpperCase() + z.slice(1)}</option>)}
                        </select>
                      </div>
                      <div className="col-span-1 flex justify-center">
                        {tables.length > 1 && (
                          <button
                            type="button"
                            onClick={() => setTables(prev => prev.filter((_, idx) => idx !== i))}
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-xs transition-colors"
                            style={{ color: 'var(--ink-3)' }}
                          >
                            ✕
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() => setTables(prev => [...prev, { ...EMPTY_TABLE }])}
                  className="mb-6 text-sm font-medium transition-colors"
                  style={{ color: 'var(--accent)', background: 'none', border: 0, padding: 0, cursor: 'pointer' }}
                >
                  {t('addTable')}
                </button>
              </div>

              {/* ── STEP 2 ── Success */}
              <div className="relative h-full min-w-full overflow-y-auto px-14 py-12" style={{ background: 'var(--bg)' }}>
                <Confetti active={showConfetti} count={48} />

                <div className="flex flex-col items-start">
                  <div
                    className="mb-6 flex h-16 w-16 items-center justify-center rounded-full"
                    style={{ background: 'color-mix(in oklab, var(--green) 14%, var(--paper))', border: '.5px solid color-mix(in oklab, var(--green) 30%, var(--line))' }}
                  >
                    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="var(--green)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="5 12 10 17 19 7" style={{ strokeDasharray: 40, strokeDashoffset: 40, animation: 'draw-check .6s .3s cubic-bezier(.2,.8,.2,1) forwards' }} />
                    </svg>
                  </div>

                  <p className="mb-2 font-mono text-[10.5px] uppercase tracking-[.18em]" style={{ color: 'var(--green)' }}>
                    {t('step3Mono')}
                  </p>
                  <h2
                    className="mb-3 font-serif font-medium leading-[.97]"
                    style={{ fontSize: 'clamp(28px, 3.8vw, 44px)', letterSpacing: '-.025em', color: 'var(--ink)' }}
                  >
                    {restaurantName || t('restaurantPlaceholder')} <em style={{ fontStyle: 'italic', color: 'var(--green)' }}>{t('step3HeadingReady')}</em>
                  </h2>
                  <p className="mb-8 text-[15px] leading-relaxed" style={{ color: 'var(--ink-2)', maxWidth: 480 }}>
                    {t('step3Sub')}
                  </p>

                  {/* Embed code */}
                  <div
                    className="mb-6 w-full max-w-lg overflow-hidden rounded-xl"
                    style={{ background: 'var(--paper)', border: '.5px solid var(--line)' }}
                  >
                    <div
                      className="flex items-center justify-between px-4 py-3"
                      style={{ borderBottom: '.5px solid var(--line)' }}
                    >
                      <p className="font-mono text-[10px] uppercase tracking-[.12em]" style={{ color: 'var(--ink-3)' }}>
                        {t('embedTitle')}
                      </p>
                      <button
                        onClick={copyEmbed}
                        className="rounded-lg px-3 py-1 text-[12px] font-medium transition-all"
                        style={copied
                          ? { background: 'color-mix(in oklab, var(--green) 10%, var(--paper))', color: 'var(--green)', border: '.5px solid color-mix(in oklab, var(--green) 25%, var(--line))' }
                          : { background: 'var(--bg)', color: 'var(--ink-2)', border: '.5px solid var(--line)' }
                        }
                      >
                        {copied ? t('copied') : t('copy')}
                      </button>
                    </div>
                    <code className="block break-all px-4 py-3 text-[12px] leading-relaxed" style={{ color: 'var(--ink-2)', fontFamily: 'var(--font-mono)' }}>
                      {embedCode}
                    </code>
                  </div>

                  {/* Quick links */}
                  <div className="mb-8 grid w-full max-w-lg grid-cols-3 gap-3">
                    {[
                      { label: t('linkReservations'), sub: t('linkReservationsSub'), href: '/reservations' },
                      { label: t('linkTables'), sub: t('linkTablesSub'), href: '/tables' },
                      { label: t('linkSettings'), sub: t('linkSettingsSub'), href: '/settings' },
                    ].map(item => (
                      <Link
                        key={item.href}
                        href={item.href}
                        className="rounded-xl p-3.5 transition-all"
                        style={{ background: 'var(--paper)', border: '.5px solid var(--line)' }}
                      >
                        <p className="text-[13.5px] font-medium" style={{ color: 'var(--ink)' }}>{item.label}</p>
                        <p className="text-[11.5px]" style={{ color: 'var(--ink-3)' }}>{item.sub}</p>
                      </Link>
                    ))}
                  </div>

                  <button
                    onClick={() => router.push('/dashboard')}
                    className="flex items-center justify-center gap-2 rounded-xl px-8 py-3.5 text-[15px] font-semibold text-white transition-all hover:-translate-y-px"
                    style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 70%, transparent)' }}
                  >
                    {t('goToDashboard')}
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Bottom actions bar */}
          {step < 2 && (
            <div
              className="flex flex-shrink-0 items-center gap-2.5 px-14 py-5"
              style={{ borderTop: '.5px solid var(--line)', background: 'var(--paper)' }}
            >
              {step > 0 && (
                <button
                  type="button"
                  onClick={() => setStep(s => s - 1)}
                  className="rounded-xl px-5 py-3.5 text-[14px] font-medium transition-colors"
                  style={{ border: '.5px solid var(--line)', background: 'transparent', color: 'var(--ink-2)' }}
                >
                  {t('back')}
                </button>
              )}
              <button
                type={step === 0 ? 'submit' : 'button'}
                form={step === 0 ? 'step0-form' : undefined}
                disabled={step === 0 ? submitting : addingTables}
                onClick={step === 1 ? onCreateTables : undefined}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl py-3.5 text-[15px] font-semibold text-white transition-all hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-60"
                style={{ background: 'var(--accent)', boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 70%, transparent)' }}
              >
                {(step === 0 ? submitting : addingTables) && (
                  <span className="h-4 w-4 rounded-full border-2 border-white/35 border-t-white" style={{ animation: 'spin .7s linear infinite' }} />
                )}
                {step === 0
                  ? submitting ? t('creating') : t('next')
                  : addingTables ? t('saving') : t('saveAndContinue')}
              </button>
              {step === 1 && (
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="text-[12.5px] transition-colors"
                  style={{ color: 'var(--ink-3)', background: 'none', border: 0, cursor: 'pointer' }}
                >
                  {t('skip')}
                </button>
              )}
            </div>
          )}
        </div>

        {/* Preview side */}
        <div
          className="hidden flex-col overflow-hidden lg:flex"
          style={{ background: 'var(--night)', borderInlineStart: '.5px solid rgba(255,255,255,.06)' }}
        >
          <div className="flex-shrink-0 px-6 pb-4 pt-5" style={{ borderBottom: '.5px solid rgba(255,255,255,.08)' }}>
            <p className="mb-3 font-mono text-[10px] uppercase tracking-[.18em]" style={{ color: 'rgba(255,255,255,.35)' }}>
              {t('previewLabel')}
            </p>
            <p
              className="font-serif font-medium leading-tight"
              style={{ fontSize: 'clamp(18px, 2vw, 26px)', letterSpacing: '-.02em', color: '#fff', minHeight: 32, transition: 'opacity .3s' }}
            >
              {previewName}
            </p>
            <p className="mt-1 font-mono text-[11.5px]" style={{ color: 'rgba(255,255,255,.4)' }}>
              {previewCity}
            </p>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-5">
            {/* Live mini floor */}
            <div
              className="mb-4 grid gap-2 rounded-xl p-4"
              style={{ background: 'rgba(255,255,255,.04)', border: '.5px solid rgba(255,255,255,.07)', gridTemplateColumns: 'repeat(3, 1fr)' }}
            >
              {tables.slice(0, 9).map((tbl, i) => (
                <div
                  key={i}
                  className="flex flex-col gap-0.5 rounded-xl p-3 transition-all"
                  style={
                    tbl.name
                      ? { background: 'color-mix(in oklab, var(--accent) 18%, transparent)', border: '.5px solid color-mix(in oklab, var(--accent) 35%, transparent)' }
                      : { background: 'rgba(255,255,255,.04)', border: '.5px solid rgba(255,255,255,.06)' }
                  }
                >
                  <span className="font-mono text-[10px]" style={{ color: 'rgba(255,255,255,.45)' }}>
                    {tbl.name || `T${String(i + 1).padStart(2, '0')}`}
                  </span>
                  <span className="font-mono text-[10px]" style={{ color: 'rgba(255,255,255,.28)' }}>
                    {tbl.capacity}p
                  </span>
                </div>
              ))}
            </div>

            <div className="space-y-2.5">
              {[
                { k: t('previewTables'), v: `${tables.filter(tbl => tbl.name).length}` },
                { k: t('previewZones'), v: [...new Set(tables.filter(tbl => tbl.name).map(tbl => tbl.zone))].length || '—' },
                { k: t('previewCapacity'), v: tables.filter(tbl => tbl.name).reduce((s, tbl) => s + Number(tbl.capacity || 0), 0) || '—' },
              ].map(({ k, v }) => (
                <div key={k} className="flex justify-between py-2.5" style={{ borderBottom: '.5px solid rgba(255,255,255,.06)', fontSize: 13.5 }}>
                  <span style={{ color: 'rgba(255,255,255,.4)' }}>{k}</span>
                  <span className="font-mono font-medium" style={{ color: '#fff' }}>{v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
