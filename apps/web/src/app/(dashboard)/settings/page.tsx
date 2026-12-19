'use client'

import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { api, getErrorMessage } from '@/lib/api'
import { normalizeTaxId } from '@/lib/taxId'
import { isRestaurantOwner } from '@/lib/postAuthRoute'
import { useAuthStore } from '@/store/auth'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import type { Restaurant } from '@opendine/types'
import { HoursEditor } from '@/components/hours-editor'
import { bookingUrl } from '@/lib/siteUrl'
import { embedLang, withLang } from '@/lib/widgetLocale'

interface SettingsForm {
  name: string
  phone: string
  description: string
  address: string
  city: string
  postal_code: string
  tax_id: string | null
  website: string
  cover_image_url: string
  duration_1_2: number
  duration_3_4: number
  duration_5_plus: number
  reservation_policy: string
  cancellation_policy: string
}
import { toast } from '@/hooks/use-toast'
import { useTranslations } from 'next-intl'


export default function SettingsPage() {
  const t = useTranslations('settings')
  // The tax id is the owner's: a manager never sees it, and the API refuses
  // their changes to it.
  const isOwner = isRestaurantOwner(useAuthStore(s => s.user?.role))
  const tCommon = useTranslations('common')
  const qc = useQueryClient()
  const [copied, setCopied] = useState(false)
  const [conciergeEnabled, setConciergeEnabled] = useState(false)
  const [agentEnabled, setAgentEnabled] = useState(true)
  const [zoneChoice, setZoneChoice] = useState(false)

  const { data: restaurants, isLoading } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
  })
  const restaurant: Restaurant | undefined = restaurants?.[0]

  useEffect(() => {
    setConciergeEnabled(restaurant?.whatsapp_enabled ?? false)
  }, [restaurant?.whatsapp_enabled])

  useEffect(() => {
    setAgentEnabled(restaurant?.agent_bookings_enabled ?? true)
  }, [restaurant?.agent_bookings_enabled])

  useEffect(() => {
    setZoneChoice(restaurant?.diner_zone_choice ?? false)
  }, [restaurant?.diner_zone_choice])

  const conciergeMutation = useMutation({
    mutationFn: (enabled: boolean) =>
      api.patch(`/restaurants/${restaurant?.id}`, { whatsapp_enabled: enabled }),
    onSuccess: (_, enabled) => {
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      toast({ title: enabled ? t('conciergeToastOn') : t('conciergeToastOff') })
    },
    onError: (e) => {
      setConciergeEnabled((prev) => !prev)
      toast({ title: getErrorMessage(e), variant: 'destructive' })
    },
  })

  const handleConciergeToggle = () => {
    const next = !conciergeEnabled
    setConciergeEnabled(next)
    conciergeMutation.mutate(next)
  }

  const agentMutation = useMutation({
    mutationFn: (enabled: boolean) =>
      api.patch(`/restaurants/${restaurant?.id}`, { agent_bookings_enabled: enabled }),
    onSuccess: (_, enabled) => {
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      toast({ title: enabled ? t('agentBookingsToastOn') : t('agentBookingsToastOff') })
    },
    onError: (e) => {
      setAgentEnabled((prev) => !prev)
      toast({ title: getErrorMessage(e), variant: 'destructive' })
    },
  })

  const handleAgentToggle = () => {
    const next = !agentEnabled
    setAgentEnabled(next)
    agentMutation.mutate(next)
  }

  const zoneChoiceMutation = useMutation({
    mutationFn: (enabled: boolean) =>
      api.patch(`/restaurants/${restaurant?.id}`, { diner_zone_choice: enabled }),
    onSuccess: (_, enabled) => {
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      toast({ title: enabled ? t('zoneChoiceToastOn') : t('zoneChoiceToastOff') })
    },
    onError: (e) => {
      setZoneChoice((prev) => !prev)
      toast({ title: getErrorMessage(e), variant: 'destructive' })
    },
  })

  const handleZoneChoiceToggle = () => {
    const next = !zoneChoice
    setZoneChoice(next)
    zoneChoiceMutation.mutate(next)
  }

  const { register, handleSubmit, formState: { errors } } = useForm<SettingsForm>({
    values: restaurant as unknown as SettingsForm,
  })

  const updateMutation = useMutation({
    // A blank tax id is sent as null, which the API reads as "leave it as it
    // is": a CIF/NIF can be corrected here but never removed.
    mutationFn: ({ tax_id, ...data }: SettingsForm) =>
      api.patch(`/restaurants/${restaurant?.id}`, {
        ...data,
        ...(isOwner && { tax_id: tax_id?.trim() ? normalizeTaxId(tax_id) : null }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      toast({ title: t('saved') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  if (isLoading) return <p className="text-muted-foreground">{t('loading')}</p>

  if (!restaurant) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">{t('title')}</h1>
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      </div>
    )
  }

  // Built once. This snippet was previously written out twice — once for the
  // <pre> and once for the clipboard handler — so the code a bar READ and the
  // code a bar PASTED were free to drift apart.
  // The widget carries its language in the URL: embedded on the restaurant's
  // own site (a cross-site iframe) the locale cookie is not sent.
  const embedLanguage = embedLang(restaurant)
  const bookingLink = bookingUrl(restaurant.slug)
  const widgetSrc = embedLanguage ? withLang(bookingLink, embedLanguage) : bookingLink
  const embedCode = `<iframe\n  src="${widgetSrc}"\n  width="420"\n  height="680"\n  frameborder="0"\n  style="border-radius:16px;box-shadow:0 4px 24px rgba(0,0,0,0.12);"\n  title="${t('embedTitle', { name: restaurant.name })}"\n></iframe>`

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </div>

      <form onSubmit={handleSubmit((d) => updateMutation.mutate(d))}>
        <div className="space-y-6">
          {/* Basic info */}
          <Card>
            <CardHeader>
              <CardTitle>{t('basicInfo')}</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>{t('name')}</Label>
                <Input {...register('name')} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('phone')}</Label>
                <Input {...register('phone')} />
              </div>
              <div className="sm:col-span-2 space-y-1.5">
                <Label>{t('description')}</Label>
                <textarea
                  {...register('description')}
                  rows={3}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring resize-none"
                />
              </div>
              <div className="space-y-1.5">
                <Label>{t('address')}</Label>
                <Input {...register('address')} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('city')}</Label>
                <Input {...register('city')} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('postalCode')}</Label>
                <Input {...register('postal_code')} />
              </div>
              {isOwner && (
                <div className="space-y-1.5">
                  <Label htmlFor="tax_id">{t('taxId')}</Label>
                  <Input
                    id="tax_id"
                    {...register('tax_id', {
                      validate: (value) =>
                        !value?.trim() ||
                        normalizeTaxId(value) !== null ||
                        t('taxIdInvalid'),
                    })}
                    placeholder={t('taxIdPlaceholder')}
                    autoComplete="off"
                    spellCheck={false}
                    aria-invalid={errors.tax_id ? true : undefined}
                    aria-describedby={errors.tax_id ? 'tax_id_error' : undefined}
                  />
                  {errors.tax_id && (
                    <p id="tax_id_error" className="text-xs text-destructive">
                      {errors.tax_id.message}
                    </p>
                  )}
                </div>
              )}
              <div className="space-y-1.5">
                <Label>{t('website')}</Label>
                <Input {...register('website')} placeholder="https://" />
              </div>
            </CardContent>
          </Card>

          {/* Cover image */}
          <Card>
            <CardHeader>
              <CardTitle>{t('coverImage')}</CardTitle>
              <CardDescription>{t('coverImageDesc')}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label>{t('coverImageUrl')}</Label>
                <Input
                  {...register('cover_image_url')}
                  placeholder="https://images.unsplash.com/…"
                />
              </div>
              {/* Live preview */}
              {restaurant.cover_image_url && (
                <div className="overflow-hidden rounded-lg border aspect-video w-full max-w-sm">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={restaurant.cover_image_url}
                    alt={t('coverImage')}
                    className="h-full w-full object-cover"
                  />
                </div>
              )}
            </CardContent>
          </Card>

          {/* Reservation rules */}
          <Card>
            <CardHeader>
              <CardTitle>{t('reservationRules')}</CardTitle>
              <CardDescription>{t('shiftDurationDesc')}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label>{t('duration12')}</Label>
                <Input type="number" {...register('duration_1_2')} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('duration34')}</Label>
                <Input type="number" {...register('duration_3_4')} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('duration5plus')}</Label>
                <Input type="number" {...register('duration_5_plus')} />
              </div>
            </CardContent>
          </Card>

          {/* Policies */}
          <Card>
            <CardHeader>
              <CardTitle>{t('policies')}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label>{t('reservationPolicy')}</Label>
                <textarea
                  {...register('reservation_policy')}
                  rows={3}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring resize-none"
                />
              </div>
              <div className="space-y-1.5">
                <Label>{t('cancellationPolicy')}</Label>
                <textarea
                  {...register('cancellation_policy')}
                  rows={3}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring resize-none"
                />
              </div>
            </CardContent>
          </Card>

          <Button type="submit" disabled={updateMutation.isPending}>
            {updateMutation.isPending ? tCommon('saving') : t('saveChanges')}
          </Button>
        </div>
      </form>

      {/* Conserje IA */}
      <Card>
          <CardHeader>
            <CardTitle>{t('conciergeTitle')}</CardTitle>
            <CardDescription>{t('conciergeDesc')}</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <span
                className={`text-sm font-medium ${
                  conciergeEnabled ? 'text-green-600' : 'text-stone-400'
                }`}
              >
                {conciergeEnabled ? t('statusActive') : t('statusInactive')}
              </span>
              <button
                type="button"
                role="switch"
                aria-checked={conciergeEnabled}
                aria-label={t('conciergeTitle')}
                onClick={handleConciergeToggle}
                disabled={conciergeMutation.isPending}
                className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 ${
                  conciergeEnabled ? 'bg-orange-500' : 'bg-stone-300'
                }`}
              >
                <span
                  className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform ${
                    conciergeEnabled ? 'translate-x-6' : 'translate-x-1'
                  }`}
                />
              </button>
            </div>
          </CardContent>
        </Card>

      {/* Agent bookings */}
      <Card>
        <CardHeader>
          <CardTitle>{t('agentBookingsTitle')}</CardTitle>
          <CardDescription>{t('agentBookingsDesc')}</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between">
            <span
              className={`text-sm font-medium ${
                agentEnabled ? 'text-green-600' : 'text-stone-400'
              }`}
            >
              {agentEnabled ? t('statusActive') : t('statusInactive')}
            </span>
            <button
              type="button"
              role="switch"
              aria-checked={agentEnabled}
              aria-label={t('agentBookingsTitle')}
              onClick={handleAgentToggle}
              disabled={agentMutation.isPending}
              className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 ${
                agentEnabled ? 'bg-orange-500' : 'bg-stone-300'
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform ${
                  agentEnabled ? 'translate-x-6' : 'translate-x-1'
                }`}
              />
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Diner chooses the zone (terrace, inside...) */}
      <Card>
        <CardHeader>
          <CardTitle>{t('zoneChoiceTitle')}</CardTitle>
          <CardDescription>{t('zoneChoiceDesc')}</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between">
            <span
              className={`text-sm font-medium ${
                zoneChoice ? 'text-green-600' : 'text-stone-400'
              }`}
            >
              {zoneChoice ? t('zoneChoiceStatusOn') : t('zoneChoiceStatusOff')}
            </span>
            <button
              type="button"
              role="switch"
              aria-checked={zoneChoice}
              aria-label={t('zoneChoiceTitle')}
              onClick={handleZoneChoiceToggle}
              disabled={zoneChoiceMutation.isPending}
              className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 ${
                zoneChoice ? 'bg-orange-500' : 'bg-stone-300'
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform ${
                  zoneChoice ? 'translate-x-6 rtl:-translate-x-6' : 'translate-x-1 rtl:-translate-x-1'
                }`}
              />
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Opening hours editor */}
      <HoursEditor restaurantId={restaurant.id} hours={restaurant.hours ?? []} />

      {/* Booking widget embed */}
      {restaurant.slug && (
        <Card>
          <CardHeader>
            <CardTitle>{t('reservationWidget')}</CardTitle>
            <CardDescription>
              {t('embedDesc')}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {/* Live preview link */}
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground">{t('preview')}</span>
              <a
                href={`/book/${restaurant.slug}`}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-orange-600 hover:underline font-medium"
              >
                /book/{restaurant.slug} ↗
              </a>
            </div>

            {/* Code snippet */}
            <div className="relative rounded-lg bg-stone-950 p-4">
              <pre className="text-xs text-stone-200 overflow-x-auto whitespace-pre-wrap break-all leading-relaxed">
                {embedCode}
              </pre>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                className="absolute top-3 end-3 text-xs h-7"
                onClick={() => {
                  navigator.clipboard.writeText(embedCode).then(() => {
                    setCopied(true)
                    setTimeout(() => setCopied(false), 2000)
                  })
                }}
              >
                {copied ? t('copied') : t('copy')}
              </Button>
            </div>

            <p className="text-xs text-muted-foreground">
              {t('embedHint')} {t('embedWorksAnywhere')}
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
