'use client'

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useLocale, useTranslations } from 'next-intl'
import { Clock, Coffee, TrendingUp } from 'lucide-react'
import { CustomerShell } from '@/components/layout/CustomerShell'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { toast } from '@/hooks/use-toast'
import { api, getErrorMessage } from '@/lib/api'
import { clockState, type ClockEventLike } from '@/lib/clockState'
import type { StaffMembership } from '@/lib/postAuthRoute'
import { useAuthStore } from '@/store/auth'

/**
 * A worker's own page: clock in and out, breaks, pending corrections to their
 * records, and their shifts. Staff other than managers land here instead of
 * the panel. Everything on it goes through the worker's own endpoints.
 */

interface Shift {
  id: string
  actual_clock_in_at?: string | null
  actual_clock_out_at?: string | null
  break_minutes: number
  overtime_minutes?: number | null
  overtime_type?: string | null
}

interface Timesheet {
  shifts: Shift[]
  total_worked_minutes: number
  total_break_minutes: number
  total_overtime_minutes: number
}

interface Correction {
  id: string
  field_name: 'clock_in' | 'clock_out' | 'notes'
  old_value: string | null
  new_value: string
  reason: string | null
}

type ClockAction = 'clockIn' | 'clockOut' | 'breakStart' | 'breakEnd'

function minutesToHM(minutes: number) {
  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`
}

function formatDateTime(iso: string | null | undefined, locale: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(locale, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatTime(iso: string, locale: string) {
  return new Date(iso).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })
}

function useTimesheet(membership: StaffMembership) {
  return useQuery<Timesheet>({
    queryKey: ['my-timesheet', membership.staff_id],
    queryFn: () =>
      api.get(`/restaurants/${membership.restaurant_id}/staff/me/timesheet`).then(r => r.data),
  })
}

export default function MiTurnoPage() {
  return (
    <CustomerShell>
      <MiTurno />
    </CustomerShell>
  )
}

function MiTurno() {
  const t = useTranslations('staff.myShift')
  const userId = useAuthStore(s => s.user?.id)
  const [chosen, setChosen] = useState<string | null>(null)
  const { data: memberships, isLoading } = useQuery<StaffMembership[]>({
    queryKey: ['staff-memberships', userId],
    queryFn: () => api.get('/staff/me/memberships').then(r => r.data),
    enabled: !!userId,
  })

  if (isLoading) return <Skeleton className="h-40 w-full" />
  const membership = memberships?.find(m => m.staff_id === chosen) ?? memberships?.[0]
  if (!membership) {
    return <p className="py-8 text-center text-muted-foreground">{t('noTeam')}</p>
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{t('title')}</h1>
        {memberships && memberships.length > 1 ? (
          <select
            aria-label={t('restaurant')}
            className="rounded-md border px-2 py-1 text-sm"
            value={membership.staff_id}
            onChange={e => setChosen(e.target.value)}
          >
            {memberships.map(m => (
              <option key={m.staff_id} value={m.staff_id}>
                {m.restaurant_name}
              </option>
            ))}
          </select>
        ) : (
          <span className="text-sm text-muted-foreground">{membership.restaurant_name}</span>
        )}
      </div>
      <ClockCard membership={membership} />
      <PendingCorrections membership={membership} />
      <ShiftHistory membership={membership} />
    </div>
  )
}

function ClockCard({ membership }: { membership: StaffMembership }) {
  const t = useTranslations('staff.myShift')
  const tStaff = useTranslations('staff')
  const locale = useLocale()
  const qc = useQueryClient()
  const { data: timesheet } = useTimesheet(membership)
  const shifts = timesheet?.shifts ?? []
  const open = shifts.find(s => s.actual_clock_in_at && !s.actual_clock_out_at)
  const staffBase = `/restaurants/${membership.restaurant_id}/staff`
  const { data: events = [] } = useQuery<ClockEventLike[]>({
    queryKey: ['my-clock-events', membership.staff_id, open?.id],
    queryFn: () =>
      api
        .get(`${staffBase}/${membership.staff_id}/clock-events`, {
          params: { from: open?.actual_clock_in_at },
        })
        .then(r => r.data),
    enabled: !!open,
  })
  const state = clockState(shifts, events)

  const paths: Record<ClockAction, string> = {
    clockIn: `${staffBase}/me/clock-in`,
    clockOut: `${staffBase}/me/clock-out`,
    breakStart: `${staffBase}/${membership.staff_id}/break-start`,
    breakEnd: `${staffBase}/${membership.staff_id}/break-end`,
  }
  const done: Record<ClockAction, string> = {
    clockIn: tStaff('clockInSuccess'),
    clockOut: tStaff('clockOutSuccess'),
    breakStart: t('breakStartSuccess'),
    breakEnd: t('breakEndSuccess'),
  }
  const act = useMutation({
    mutationFn: (action: ClockAction) => api.post(paths[action], {}),
    onSuccess: (_, action) => {
      toast({ title: done[action] })
      qc.invalidateQueries({ queryKey: ['my-timesheet', membership.staff_id] })
      qc.invalidateQueries({ queryKey: ['my-clock-events', membership.staff_id] })
    },
    onError: e => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const status =
    state.kind === 'off'
      ? t('offShift')
      : t(state.kind === 'working' ? 'workingSince' : 'onBreakSince', {
          time: formatTime(state.since, locale),
        })
  const buttons: { action: ClockAction; label: string; primary?: boolean }[] =
    state.kind === 'off'
      ? [{ action: 'clockIn', label: tStaff('clockIn'), primary: true }]
      : state.kind === 'working'
        ? [
            { action: 'breakStart', label: tStaff('compliance.breakStart') },
            { action: 'clockOut', label: tStaff('clockOut'), primary: true },
          ]
        : [{ action: 'breakEnd', label: tStaff('compliance.breakEnd'), primary: true }]

  return (
    <Card>
      <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-6">
        <p className="text-lg font-medium">{status}</p>
        <div className="flex flex-wrap gap-2">
          {buttons.map(b => (
            <Button
              key={b.action}
              variant={b.primary ? 'default' : 'outline'}
              disabled={act.isPending || !timesheet}
              onClick={() => act.mutate(b.action)}
            >
              {b.label}
            </Button>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

function PendingCorrections({ membership }: { membership: StaffMembership }) {
  const t = useTranslations('staff.myShift')
  const tCorr = useTranslations('compliance.corrections')
  const locale = useLocale()
  const qc = useQueryClient()
  const base = `/restaurants/${membership.restaurant_id}`
  const { data: corrections = [] } = useQuery<Correction[]>({
    queryKey: ['my-corrections', membership.staff_id],
    queryFn: () => api.get(`${base}/staff/me/corrections`).then(r => r.data),
  })
  const answer = useMutation({
    mutationFn: ({ id, verdict }: { id: string; verdict: 'approve' | 'reject' }) =>
      api.post(`${base}/corrections/${id}/${verdict}`),
    onSuccess: (_, { verdict }) => {
      toast({ title: tCorr(verdict === 'approve' ? 'approveSuccess' : 'rejectSuccess') })
      qc.invalidateQueries({ queryKey: ['my-corrections', membership.staff_id] })
      qc.invalidateQueries({ queryKey: ['my-timesheet', membership.staff_id] })
    },
    onError: () => toast({ title: tCorr('actionError'), variant: 'destructive' }),
  })

  if (corrections.length === 0) return null

  const shown = (c: Correction, value: string | null) =>
    c.field_name === 'notes' ? (value ?? '—') : formatDateTime(value, locale)

  return (
    <section className="space-y-3">
      <div>
        <h2 className="text-lg font-semibold">{t('correctionsTitle')}</h2>
        <p className="text-sm text-muted-foreground">{t('correctionsHelp')}</p>
      </div>
      {corrections.map(c => (
        <Card key={c.id}>
          <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-4">
            <div className="space-y-1">
              <p className="font-medium">
                {tCorr(`fieldLabels.${c.field_name}`)}: {shown(c, c.old_value)} → {shown(c, c.new_value)}
              </p>
              {c.reason && (
                <p className="text-sm text-muted-foreground">{t('reason', { reason: c.reason })}</p>
              )}
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={answer.isPending}
                onClick={() => answer.mutate({ id: c.id, verdict: 'reject' })}
              >
                {tCorr('reject')}
              </Button>
              <Button
                disabled={answer.isPending}
                onClick={() => answer.mutate({ id: c.id, verdict: 'approve' })}
              >
                {tCorr('approve')}
              </Button>
            </div>
          </CardContent>
        </Card>
      ))}
    </section>
  )
}

function ShiftHistory({ membership }: { membership: StaffMembership }) {
  const t = useTranslations('staff.history')
  const locale = useLocale()
  const { data, isLoading } = useTimesheet(membership)

  if (isLoading) return <Skeleton className="h-32 w-full" />

  const totals = [
    { icon: Clock, label: t('workedHours'), minutes: data?.total_worked_minutes ?? 0 },
    { icon: Coffee, label: t('breaks'), minutes: data?.total_break_minutes ?? 0 },
    { icon: TrendingUp, label: t('overtime'), minutes: data?.total_overtime_minutes ?? 0 },
  ]

  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold">{t('title')}</h2>
      <div className="grid grid-cols-3 gap-3">
        {totals.map(({ icon: Icon, label, minutes }) => (
          <Card key={label}>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
                <Icon className="h-4 w-4" />
                {label}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xl font-bold">{minutesToHM(minutes)}</p>
            </CardContent>
          </Card>
        ))}
      </div>
      <div className="space-y-3">
        {(data?.shifts ?? []).map(shift => (
          <Card key={shift.id}>
            <CardContent className="pt-4">
              <div className="flex items-start justify-between">
                <div className="space-y-1">
                  <p className="text-sm text-muted-foreground">{t('clockIn')}</p>
                  <p className="font-medium">{formatDateTime(shift.actual_clock_in_at, locale)}</p>
                </div>
                <div className="space-y-1 text-end">
                  <p className="text-sm text-muted-foreground">{t('clockOut')}</p>
                  <p className="font-medium">{formatDateTime(shift.actual_clock_out_at, locale)}</p>
                </div>
              </div>
              {shift.break_minutes > 0 && (
                <p className="mt-2 text-sm text-muted-foreground">
                  {t('breakDuration', { time: minutesToHM(shift.break_minutes) })}
                </p>
              )}
              {shift.overtime_minutes != null && (
                <p className="mt-1 text-sm text-orange-600">
                  {shift.overtime_type === 'pay'
                    ? t('overtimePay', { time: minutesToHM(shift.overtime_minutes) })
                    : t('overtimeTimeOff', { time: minutesToHM(shift.overtime_minutes) })}
                </p>
              )}
            </CardContent>
          </Card>
        ))}
        {(data?.shifts ?? []).length === 0 && (
          <p className="py-8 text-center text-muted-foreground">{t('noShifts')}</p>
        )}
      </div>
    </section>
  )
}
