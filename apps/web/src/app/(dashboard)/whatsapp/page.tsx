'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { MessageCircle, CheckCircle2, Circle, Bot, UtensilsCrossed, type LucideIcon } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { toast } from '@/hooks/use-toast'
import { useTranslations } from 'next-intl'

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface RestaurantSettings {
  id: string
  name: string
  whatsapp_enabled?: boolean
  whatsapp_number?: string
}

// ---------------------------------------------------------------------------
// Toggle component
// ---------------------------------------------------------------------------

function Toggle({
  enabled,
  onChange,
  disabled,
}: {
  enabled: boolean
  onChange: (v: boolean) => void
  disabled?: boolean
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      disabled={disabled}
      onClick={() => onChange(!enabled)}
      className={[
        'relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent',
        'transition-colors duration-200 ease-in-out focus-visible:outline-none focus-visible:ring-2',
        'focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50',
        enabled ? 'bg-primary' : 'bg-input',
      ].join(' ')}
    >
      <span
        className={[
          'pointer-events-none inline-block h-5 w-5 rounded-full bg-background shadow-lg',
          'ring-0 transition duration-200 ease-in-out',
          enabled ? 'translate-x-5' : 'translate-x-0',
        ].join(' ')}
      />
    </button>
  )
}

// ---------------------------------------------------------------------------
// Setup checklist item
// ---------------------------------------------------------------------------

function ChecklistItem({ done, label }: { done: boolean; label: string }) {
  return (
    <li className="flex items-center gap-2.5 text-sm">
      {done ? (
        <CheckCircle2 className="h-4 w-4 shrink-0 text-green-500" />
      ) : (
        <Circle className="h-4 w-4 shrink-0 text-muted-foreground/40" />
      )}
      <span className={done ? 'text-foreground' : 'text-muted-foreground'}>{label}</span>
    </li>
  )
}

// ---------------------------------------------------------------------------
// How-it-works step
// ---------------------------------------------------------------------------

function HowItWorksStep({
  icon: Icon,
  title,
  description,
  stepLabel,
}: {
  icon: LucideIcon
  title: string
  description: string
  stepLabel: string
}) {
  return (
    <div className="flex gap-4">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-muted">
        <Icon className="h-5 w-5 text-muted-foreground" aria-hidden="true" />
      </div>
      <div className="min-w-0 pt-1">
        <p className="text-sm font-semibold">
          <span className="me-2 text-xs font-normal text-muted-foreground">{stepLabel}</span>
          {title}
        </p>
        <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function WhatsAppPage() {
  const t = useTranslations('whatsapp')
  const { user } = useAuthStore()
  const qc = useQueryClient()
  const [toggling, setToggling] = useState(false)

  // Fetch restaurant
  const { data: restaurants, isLoading } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
    enabled: !!user,
  })

  const restaurant: RestaurantSettings | undefined = restaurants?.[0]
  const restaurantId = restaurant?.id

  // Fetch WhatsApp settings — gracefully handle 404 / endpoint-not-ready
  const {
    data: waSettings,
    isLoading: waLoading,
    isError: waError,
  } = useQuery<{ whatsapp_enabled: boolean; whatsapp_number?: string } | null>({
    queryKey: ['whatsapp-settings', restaurantId],
    queryFn: async () => {
      try {
        const res = await api.get(`/restaurants/${restaurantId}/settings`)
        return res.data
      } catch {
        // Endpoint may not exist yet — return null to show pending state
        return null
      }
    },
    enabled: !!restaurantId,
  })

  // Toggle mutation
  const toggleMutation = useMutation({
    mutationFn: async (enabled: boolean) => {
      await api.post(`/restaurants/${restaurantId}/settings`, {
        whatsapp_enabled: enabled,
      })
      return enabled
    },
    onMutate: () => setToggling(true),
    onSuccess: (enabled) => {
      qc.invalidateQueries({ queryKey: ['whatsapp-settings', restaurantId] })
      toast({
        title: enabled ? t('toastActivated') : t('toastDeactivated'),
      })
    },
    onError: (e) =>
      toast({
        title: getErrorMessage(e),
        variant: 'destructive',
      }),
    onSettled: () => setToggling(false),
  })

  const endpointReady = waSettings !== null && !waError
  const whatsappEnabled = waSettings?.whatsapp_enabled ?? false
  const whatsappNumber = waSettings?.whatsapp_number ?? restaurant?.whatsapp_number

  // Checklist items — only number + webhook are dynamic; rest are always static
  const checklist = [
    { done: !!whatsappNumber, label: t('checklistNumber') },
    { done: false, label: t('checklistWebhook') },
    { done: false, label: t('checklistApiKey') },
    { done: !!restaurantId, label: t('checklistCode') },
  ]

  if (isLoading) {
    return <p className="text-muted-foreground">{t('loading')}</p>
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight">
          <MessageCircle className="h-6 w-6 text-green-500" />
          {t('headerTitle')}
        </h1>
        <p className="mt-0.5 text-muted-foreground">
          {t('headerSubtitle')}
        </p>
      </div>

      {/* Status card */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">{t('conciergeStatus')}</CardTitle>
          <CardDescription>{t('statusDescription')}</CardDescription>
        </CardHeader>
        <CardContent>
          {waLoading ? (
            <p className="text-sm text-muted-foreground">{t('loadingStatus')}</p>
          ) : !endpointReady ? (
            // Backend not set up yet — show pending state gracefully
            <div className="flex items-center justify-between rounded-lg border border-dashed p-4">
              <div>
                <p className="text-sm font-medium text-muted-foreground">
                  {t('requiresSetup')}
                </p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {t('requiresSetupDesc')}
                </p>
              </div>
              <Toggle enabled={false} onChange={() => {}} disabled />
            </div>
          ) : (
            <div className="flex items-center justify-between rounded-lg border p-4">
              <div>
                <p className="text-sm font-medium">
                  {whatsappEnabled ? (
                    <span className="flex items-center gap-1.5 text-green-600">
                      <span className="inline-block h-2 w-2 rounded-full bg-green-500" />
                      {t('conciergeActive')}
                    </span>
                  ) : (
                    <span className="flex items-center gap-1.5 text-muted-foreground">
                      <span className="inline-block h-2 w-2 rounded-full bg-muted-foreground/40" />
                      {t('conciergeInactive')}
                    </span>
                  )}
                </p>
                {whatsappNumber && (
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {t('numberLabel', { number: whatsappNumber })}
                  </p>
                )}
              </div>
              <Toggle
                enabled={whatsappEnabled}
                onChange={(v) => toggleMutation.mutate(v)}
                disabled={toggling}
              />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Setup checklist */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">{t('checklistTitle')}</CardTitle>
          <CardDescription>{t('checklistDesc')}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <ul className="space-y-3">
            {checklist.map((item) => (
              <ChecklistItem key={item.label} done={item.done} label={item.label} />
            ))}
          </ul>
          <div className="rounded-lg bg-muted/60 px-4 py-3 text-sm text-muted-foreground">
            {t('contactHelp')}
          </div>
        </CardContent>
      </Card>

      {/* How it works */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">{t('howItWorksTitle')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <HowItWorksStep
            stepLabel={t('stepLabel', { n: 1 })}
            icon={UtensilsCrossed}
            title={t('step1Title')}
            description={t('step1Desc')}
          />
          <HowItWorksStep
            stepLabel={t('stepLabel', { n: 2 })}
            icon={Bot}
            title={t('step2Title')}
            description={t('step2Desc')}
          />
          <HowItWorksStep
            stepLabel={t('stepLabel', { n: 3 })}
            icon={CheckCircle2}
            title={t('step3Title')}
            description={t('step3Desc')}
          />
        </CardContent>
      </Card>

      {/* Conversation history placeholder */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">{t('recentTitle')}</CardTitle>
          <CardDescription>{t('recentDesc')}</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="py-12 text-center">
            <Bot className="mx-auto mb-3 h-10 w-10 text-muted-foreground/20" />
            <p className="text-sm text-muted-foreground">{t('recentEmpty')}</p>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
