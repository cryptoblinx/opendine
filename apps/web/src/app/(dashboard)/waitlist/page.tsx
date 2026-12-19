'use client'

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCircle2, Clock, X } from 'lucide-react'
import type { WaitlistEntry } from '@opendine/types'
import { toast } from '@/hooks/use-toast'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { useLocale, useTranslations } from 'next-intl'
import { appLocale } from '@/i18n/locales'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { formatDate, statusColor, statusLabel } from '@/lib/utils'

function fmtPhone(phone?: string) {
  return phone ? (
    <a href={`tel:${phone}`} className="hover:underline">
      {phone}
    </a>
  ) : null
}

export default function WaitlistPage() {
  const { user } = useAuthStore()
  const t = useTranslations('waitlist')
  const locale = appLocale(useLocale())
  const qc = useQueryClient()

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

  const { data: entries = [], isLoading, isError } = useQuery<WaitlistEntry[]>({
    queryKey: ['waitlist', restaurantId],
    queryFn: () => api.get(`/waitlist/restaurant/${restaurantId}`).then((r) => r.data),
    enabled: !!restaurantId,
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.patch(`/waitlist/${id}`, { status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['waitlist'] })
      toast({ title: t('updated') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const convertMutation = useMutation({
    mutationFn: (id: string) => api.post(`/waitlist/${id}/convert`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['waitlist'] })
      qc.invalidateQueries({ queryKey: ['reservations'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
      toast({ title: t('converted') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const active = entries
    .filter((e) => e.status === 'waiting' || e.status === 'notified')
    .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime())
  const past = entries
    .filter((e) => e.status !== 'waiting' && e.status !== 'notified')
    .sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">
          {isLoading ? (
            <Skeleton className="inline-block h-4 w-48" />
          ) : (
            active.length === 1 ? t('activeCount', { count: 1 }) : t('activeCountPlural', { count: active.length })
          )}
        </p>
      </div>

      {!hasRestaurant && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      )}

      {isError && (
        <Card className="border-destructive/30">
          <CardContent className="py-4 text-sm text-destructive">
            {t('loadError')}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="pt-6">
          {isLoading ? (
            <div className="space-y-4">
              {[1, 2, 3].map((i) => (
                <div key={i} className="flex items-center gap-4 py-2">
                  <div className="flex-1 space-y-2">
                    <Skeleton className="h-4 w-48" />
                    <Skeleton className="h-3 w-64" />
                  </div>
                  <Skeleton className="h-8 w-24 rounded-md" />
                </div>
              ))}
            </div>
          ) : active.length === 0 ? (
            <div className="py-12 text-center">
              <Clock className="mx-auto mb-3 h-8 w-8 text-muted-foreground/30" />
              <p className="text-sm text-muted-foreground">{t('empty')}</p>
            </div>
          ) : (
            <div className="-mx-6 divide-y">
              {active.map((entry) => {
                const name = (entry.user as { full_name?: string } | undefined)?.full_name ?? 'Cliente'
                const phone = (entry.user as { phone?: string } | undefined)?.phone

                return (
                  <div
                    key={entry.id}
                    className="flex flex-col gap-3 px-6 py-4 transition-colors hover:bg-muted/30 sm:flex-row sm:items-center sm:gap-4"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="font-medium">{name}</p>
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${statusColor(entry.status)}`}
                        >
                          {statusLabel(entry.status, locale)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-sm text-muted-foreground">
                        {formatDate(String(entry.requested_date), 'PPP', locale)} · {entry.requested_time} · {entry.party_size}{' '}
                        {entry.party_size === 1 ? t('person') : t('persons')}
                        {phone && (
                          <>
                            {' · '}
                            <span className="text-muted-foreground">{fmtPhone(phone)}</span>
                          </>
                        )}
                      </p>
                      {entry.notes && <p className="mt-0.5 truncate text-xs text-muted-foreground">{entry.notes}</p>}
                    </div>

                    <div className="flex shrink-0 gap-2">
                      {(entry.status === 'waiting' || entry.status === 'notified') && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => convertMutation.mutate(entry.id)}
                          disabled={convertMutation.isPending}
                        >
                          <CheckCircle2 className="me-1.5 h-3.5 w-3.5" />
                          {t('assignTable')}
                        </Button>
                      )}
                      {entry.status === 'waiting' && (
                        <Button
                          size="sm"
                          onClick={() => updateMutation.mutate({ id: entry.id, status: 'notified' })}
                          disabled={updateMutation.isPending || convertMutation.isPending}
                        >
                          <Bell className="me-1.5 h-3.5 w-3.5" />
                          {t('notify')}
                        </Button>
                      )}
                      {(entry.status === 'waiting' || entry.status === 'notified') && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => updateMutation.mutate({ id: entry.id, status: 'cancelled' })}
                          disabled={updateMutation.isPending || convertMutation.isPending}
                        >
                          <X className="me-1 h-3.5 w-3.5" />
                          {t('cancel')}
                        </Button>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {past.length > 0 && (
        <div>
          <p className="mb-3 text-sm font-medium text-muted-foreground">{t('recentHistory')}</p>
          <Card>
            <CardContent className="pt-0">
              <div className="-mx-6 divide-y">
                {past.slice(0, 10).map((entry) => {
                  const name = (entry.user as { full_name?: string } | undefined)?.full_name ?? 'Cliente'
                  return (
                    <div key={entry.id} className="flex items-center gap-4 px-6 py-3 opacity-60">
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium">{name}</p>
                        <p className="text-xs text-muted-foreground">
                          {formatDate(String(entry.requested_date), 'PPP', locale)} · {entry.party_size} {entry.party_size === 1 ? t('person') : t('persons')}
                        </p>
                      </div>
                      <span
                        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusColor(entry.status)}`}
                      >
                        {statusLabel(entry.status, locale)}
                      </span>
                    </div>
                  )
                })}
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
