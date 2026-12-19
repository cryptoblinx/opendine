'use client'

import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { addDays, parseISO } from 'date-fns'
import { useTranslations, useLocale } from 'next-intl'
import {
  CalendarDays,
  CheckCircle,
  ChevronLeft,
  ChevronRight,
  List,
  Plus,
  XCircle,
} from 'lucide-react'
import type { Reservation } from '@opendine/types'
import { toast } from '@/hooks/use-toast'
import { api, getErrorMessage, normalizeItems } from '@/lib/api'
import { fetchAllReservations } from '@/lib/fetchAllReservations'
import { monthRange } from '@/lib/monthRange'
import { appLocale } from '@/i18n/locales'
import { statusColor, statusLabel } from '@/lib/utils'
import { useAuthStore } from '@/store/auth'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'

interface WalkInForm {
  guest_name: string
  guest_phone: string
  party_size: number
  reservation_date: string
  reservation_start: string
  notes: string
}

type ViewMode = 'list' | 'calendar'

function fmtTime(val: unknown): string {
  return String(val).slice(0, 5)
}

function todayStr() {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function shiftDate(d: string, days: number): string {
  const dt = addDays(parseISO(d), days)
  const y = dt.getFullYear()
  const m = String(dt.getMonth() + 1).padStart(2, '0')
  const day = String(dt.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function monthPrefix(dateIso: string) {
  return dateIso.slice(0, 7)
}

function buildMonthGrid(dateIso: string) {
  const base = parseISO(`${monthPrefix(dateIso)}-01`)
  const year = base.getFullYear()
  const month = base.getMonth()
  const firstDay = new Date(year, month, 1).getDay() // Sunday = 0
  const daysInMonth = new Date(year, month + 1, 0).getDate()

  const cells: Array<{ kind: 'blank' } | { kind: 'day'; date: string; day: number }> = []
  for (let i = 0; i < firstDay; i += 1) cells.push({ kind: 'blank' })
  for (let day = 1; day <= daysInMonth; day += 1) {
    const mo = String(month + 1).padStart(2, '0')
    const dd = String(day).padStart(2, '0')
    cells.push({ kind: 'day', day, date: `${year}-${mo}-${dd}` })
  }
  while (cells.length % 7 !== 0) cells.push({ kind: 'blank' })
  return { year, month, cells }
}

export default function ReservationsPage() {
  const { user } = useAuthStore()
  const qc = useQueryClient()
  const t = useTranslations('reservations')
  const tCommon = useTranslations('common')
  const locale = useLocale()
  const [date, setDate] = useState(todayStr())
  const [viewMode, setViewMode] = useState<ViewMode>('list')
  const [walkInOpen, setWalkInOpen] = useState(false)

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

  const { data: dayData, isLoading: dayLoading, isError: dayError } = useQuery({
    queryKey: ['reservations', restaurantId, date],
    queryFn: () =>
      api
        .get(`/reservations/restaurant/${restaurantId}`, { params: { date, size: 200 } })
        .then((r) => r.data),
    enabled: !!restaurantId,
  })

  const { data: monthData, isLoading: monthLoading, isError: monthError } = useQuery({
    queryKey: ['reservations-month', restaurantId, monthPrefix(date)],
    // Only the month on screen, every page of it. This used to take the
    // newest 200 bookings of any date, so a busy restaurant's older months
    // came up empty.
    queryFn: () =>
      fetchAllReservations(
        (url, config) => api.get(url, config),
        restaurantId as string,
        monthRange(date),
      ),
    enabled: !!restaurantId && viewMode === 'calendar',
  })

  const reservations = normalizeItems<Reservation>(dayData)
  const sorted = [...reservations].sort((a, b) =>
    String(a.reservation_start).localeCompare(String(b.reservation_start))
  )

  const monthlyReservations = useMemo(
    () =>
      normalizeItems<Reservation>(monthData).filter((r) =>
        String(r.reservation_date).startsWith(monthPrefix(date))
      ),
    [monthData, date]
  )

  const statsByDate = useMemo(() => {
    const byDate: Record<string, { total: number; confirmed: number; pending: number; noShow: number }> = {}
    for (const r of monthlyReservations) {
      const key = String(r.reservation_date)
      const current = byDate[key] ?? { total: 0, confirmed: 0, pending: 0, noShow: 0 }
      current.total += 1
      if (r.status === 'confirmed') current.confirmed += 1
      if (r.status === 'pending') current.pending += 1
      if (r.status === 'no_show') current.noShow += 1
      byDate[key] = current
    }
    return byDate
  }, [monthlyReservations])

  const confirmed = reservations.filter((r) => r.status === 'confirmed').length
  const pending = reservations.filter((r) => r.status === 'pending').length
  const noShow = reservations.filter((r) => r.status === 'no_show').length
  const cancelled = reservations.filter((r) => r.status === 'cancelled').length

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.patch(`/reservations/${id}`, { status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reservations'] })
      qc.invalidateQueries({ queryKey: ['reservations-month'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
      toast({ title: t('updated') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { isSubmitting },
  } = useForm<WalkInForm>({
    defaultValues: {
      reservation_date: date,
      party_size: 2,
    },
  })

  const createWalkIn = async (form: WalkInForm) => {
    if (!restaurantId) {
      toast({ title: t('noRestaurantError'), variant: 'destructive' })
      return
    }
    const notes = [`Walk-in: ${form.guest_name}`, form.guest_phone ? `Tel: ${form.guest_phone}` : '', form.notes]
      .filter(Boolean)
      .join(' | ')

    try {
      await api.post('/reservations', {
        restaurant_id: restaurantId,
        party_size: Number(form.party_size),
        reservation_date: form.reservation_date,
        reservation_start: form.reservation_start,
        source: 'walk_in',
        notes,
      })
    } catch (e) {
      // Previously unhandled: on failure the dialog silently stalled with no
      // feedback. Surface the error and keep the form open for retry (F-038).
      toast({ title: getErrorMessage(e), variant: 'destructive' })
      return
    }

    qc.invalidateQueries({ queryKey: ['reservations'] })
    qc.invalidateQueries({ queryKey: ['reservations-month'] })
    qc.invalidateQueries({ queryKey: ['stats'] })
    toast({ title: t('walkInCreated') })
    setWalkInOpen(false)
    reset({ reservation_date: date, party_size: 2, guest_name: '', guest_phone: '', reservation_start: '', notes: '' })
  }

  const dateLabel = parseISO(date).toLocaleDateString(locale, { weekday: 'long', day: 'numeric', month: 'long' })
  const monthMeta = buildMonthGrid(date)
  const monthLabel = new Date(monthMeta.year, monthMeta.month, 1).toLocaleDateString(locale, {
    month: 'long',
    year: 'numeric',
  })
  const hasListError = viewMode === 'list' && dayError
  const hasCalendarError = viewMode === 'calendar' && monthError

  const calDays = [t('calDom'), t('calLun'), t('calMar'), t('calMie'), t('calJue'), t('calVie'), t('calSab')]

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
          <p className="text-muted-foreground">{t('subtitle')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-md border p-1">
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs ${viewMode === 'list' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'}`}
            >
              <List className="h-3.5 w-3.5" />
              {t('list')}
            </button>
            <button
              type="button"
              onClick={() => setViewMode('calendar')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs ${viewMode === 'calendar' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'}`}
            >
              <CalendarDays className="h-3.5 w-3.5" />
              {t('calendar')}
            </button>
          </div>
          <Button onClick={() => setWalkInOpen(true)} disabled={!hasRestaurant}>
            <Plus className="me-1.5 h-4 w-4" />
            {t('new')}
          </Button>
        </div>
      </div>

      {!hasRestaurant && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      )}

      {(hasListError || hasCalendarError) && (
        <Card className="border-destructive/30">
          <CardContent className="py-4 text-sm text-destructive">
            {t('loadError')}
          </CardContent>
        </Card>
      )}

      <div className="flex items-center gap-2">
        <Button variant="outline" size="icon" onClick={() => setDate(shiftDate(date, -1))}>
          <ChevronLeft className="h-4 w-4 rtl:rotate-180" />
        </Button>
        <div className="flex-1 text-center sm:w-56 sm:flex-none">
          <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="text-center" />
        </div>
        <Button variant="outline" size="icon" onClick={() => setDate(shiftDate(date, 1))}>
          <ChevronRight className="h-4 w-4 rtl:rotate-180" />
        </Button>
        {date !== todayStr() && (
          <Button variant="ghost" size="sm" onClick={() => setDate(todayStr())}>
            {t('today')}
          </Button>
        )}
      </div>

      {viewMode === 'list' && !dayLoading && reservations.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {[
            { label: `${reservations.length} ${t('summaryTotal')}`, color: 'bg-muted text-foreground' },
            { label: `${confirmed} ${t('summaryConfirmed')}`, color: 'bg-green-100 text-green-800' },
            { label: `${pending} ${t('summaryPending')}`, color: 'bg-amber-100 text-amber-800' },
            { label: `${noShow} ${t('summaryNoShow')}`, color: 'bg-gray-100 text-gray-700' },
            { label: `${cancelled} ${t('summaryCancelled')}`, color: 'bg-red-100 text-red-800' },
          ].map(({ label, color }) => (
            <span key={label} className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-medium ${color}`}>
              {label}
            </span>
          ))}
        </div>
      )}

      {viewMode === 'list' ? (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base capitalize">{dateLabel}</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            {dayLoading ? (
              <div className="space-y-3">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="flex items-center gap-4 py-1">
                    <Skeleton className="h-5 w-12" />
                    <div className="flex-1 space-y-1.5">
                      <Skeleton className="h-4 w-48" />
                      <Skeleton className="h-3 w-32" />
                    </div>
                    <Skeleton className="h-6 w-24 rounded-full" />
                    <Skeleton className="h-8 w-28 rounded-md" />
                  </div>
                ))}
              </div>
            ) : sorted.length === 0 ? (
              <div className="py-16 text-center">
                <p className="text-sm text-muted-foreground">{t('noDay')}</p>
              </div>
            ) : (
              <div className="-mx-6 overflow-x-auto">
                <table className="min-w-[640px] w-full text-sm">
                  <thead>
                    <tr className="border-b">
                      <th className="px-6 pb-3 text-start text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('time')}
                      </th>
                      <th className="pb-3 pe-4 text-start text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('customer')}
                      </th>
                      <th className="pb-3 pe-4 text-start text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('colPersons')}
                      </th>
                      <th className="pb-3 pe-4 text-start text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('table')}
                      </th>
                      <th className="pb-3 pe-4 text-start text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('status')}
                      </th>
                      <th className="pb-3 pe-6 text-end text-xs font-medium uppercase tracking-wide text-muted-foreground">
                        {t('colActions')}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {sorted.map((r) => {
                      const guestName = (r.user as { full_name?: string } | undefined)?.full_name ?? '-'
                      const guestPhone = (r.user as { phone?: string } | undefined)?.phone
                      const tableName = (r.table as { name?: string } | undefined)?.name
                      return (
                        <tr key={r.id} className="group transition-colors hover:bg-muted/30">
                          <td className="px-6 py-3">
                            <span className="font-mono text-sm font-semibold tabular-nums">{fmtTime(r.reservation_start)}</span>
                            <span className="ms-1 text-xs text-muted-foreground">- {fmtTime(r.reservation_end)}</span>
                          </td>
                          <td className="py-3 pe-4">
                            <div className="flex items-center gap-1.5">
                              <p className="font-medium">{r.source === 'agent' ? (r.special_requests?.match(/Agent booking for: ([^(]+)/)?.[1]?.trim() ?? guestName) : guestName}</p>
                              {r.source === 'agent' && (
                                <span className="inline-flex items-center rounded-full bg-violet-100 px-1.5 py-0.5 text-[10px] font-medium text-violet-700">AI</span>
                              )}
                            </div>
                            {guestPhone && r.source !== 'agent' && <p className="text-xs text-muted-foreground">{guestPhone}</p>}
                            {r.source === 'agent' && r.special_requests && (
                              <p className="max-w-[200px] truncate text-xs text-muted-foreground" title={r.special_requests}>
                                {r.special_requests.replace('Agent booking for: ', '')}
                              </p>
                            )}
                            {r.notes && r.source !== 'agent' && (
                              <p className="max-w-[200px] truncate text-xs text-muted-foreground" title={r.notes}>
                                {r.notes}
                              </p>
                            )}
                          </td>
                          <td className="py-3 pe-4 tabular-nums">{r.party_size}</td>
                          <td className="py-3 pe-4 text-muted-foreground">{tableName ?? '-'}</td>
                          <td className="py-3 pe-4">
                            <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusColor(r.status)}`}>
                              {statusLabel(r.status, appLocale(locale))}
                            </span>
                          </td>
                          <td className="py-3 pe-6">
                            <div className="flex justify-end gap-1.5">
                              {r.status === 'confirmed' && (
                                <>
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    className="h-7 px-2 text-xs text-green-700 hover:bg-green-50 hover:text-green-800"
                                    onClick={() => updateMutation.mutate({ id: r.id, status: 'completed' })}
                                    disabled={updateMutation.isPending}
                                  >
                                    <CheckCircle className="me-1 h-3.5 w-3.5" />
                                    {t('completedAction')}
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    className="h-7 px-2 text-xs text-gray-600 hover:bg-gray-100"
                                    onClick={() => updateMutation.mutate({ id: r.id, status: 'no_show' })}
                                    disabled={updateMutation.isPending}
                                  >
                                    <XCircle className="me-1 h-3.5 w-3.5" />
                                    {t('noShowAction')}
                                  </Button>
                                </>
                              )}
                              {r.status === 'pending' && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-7 px-2 text-xs"
                                  onClick={() => updateMutation.mutate({ id: r.id, status: 'confirmed' })}
                                  disabled={updateMutation.isPending}
                                >
                                  {t('confirmAction')}
                                </Button>
                              )}
                            </div>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="capitalize">{monthLabel}</CardTitle>
          </CardHeader>
          <CardContent>
            {monthLoading ? (
              <div className="space-y-3">
                <Skeleton className="h-8 w-full" />
                <Skeleton className="h-40 w-full" />
              </div>
            ) : (
              <div className="space-y-2">
                <div className="grid grid-cols-7 text-center text-xs font-medium uppercase text-muted-foreground">
                  {calDays.map((d) => (
                    <div key={d} className="py-2">
                      {d}
                    </div>
                  ))}
                </div>
                <div className="grid grid-cols-7 gap-1">
                  {monthMeta.cells.map((cell, idx) => {
                    if (cell.kind === 'blank') {
                      return <div key={`blank-${idx}`} className="h-20 rounded-md border bg-muted/20" />
                    }
                    const stats = statsByDate[cell.date]
                    const selected = cell.date === date
                    const isToday = cell.date === todayStr()
                    return (
                      <button
                        key={cell.date}
                        type="button"
                        onClick={() => {
                          setDate(cell.date)
                          setViewMode('list')
                        }}
                        className={`h-20 rounded-md border p-2 text-start transition-colors ${
                          selected ? 'border-primary bg-primary/10' : 'hover:bg-muted/40'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className={`text-sm font-medium ${isToday ? 'text-primary' : ''}`}>{cell.day}</span>
                          {stats?.total ? (
                            <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px]">{stats.total}</span>
                          ) : null}
                        </div>
                        {stats ? (
                          <div className="mt-2 space-y-1 text-[10px] text-muted-foreground">
                            <p>{stats.confirmed} {t('confAbbr')}</p>
                            <p>{stats.pending} {t('pendAbbr')}</p>
                          </div>
                        ) : (
                          <p className="mt-2 text-[10px] text-muted-foreground/70">{t('calNoReservations')}</p>
                        )}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Dialog open={walkInOpen} onOpenChange={setWalkInOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t('newWalkin')}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSubmit(createWalkIn)} className="mt-2 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="col-span-2 space-y-1.5">
                <Label>{t('customerName')}</Label>
                <Input {...register('guest_name', { required: true })} placeholder={t('guestNamePlaceholder')} autoFocus />
              </div>
              <div className="col-span-2 space-y-1.5">
                <Label>{t('phone')}</Label>
                <Input {...register('guest_phone')} placeholder="+34 612 345 678" type="tel" />
              </div>
              <div className="space-y-1.5">
                <Label>{t('guests')} *</Label>
                <Input type="number" min={1} max={20} {...register('party_size', { required: true, min: 1, max: 20 })} />
              </div>
              <div className="space-y-1.5">
                <Label>{t('dateLabel')}</Label>
                <Input type="date" {...register('reservation_date', { required: true })} />
              </div>
              <div className="col-span-2 space-y-1.5">
                <Label>{t('arrivalTime')}</Label>
                <Input type="time" step={1800} {...register('reservation_start', { required: true })} />
              </div>
              <div className="col-span-2 space-y-1.5">
                <Label>{t('additionalNotes')}</Label>
                <Textarea {...register('notes')} placeholder={t('notesPlaceholder')} rows={2} />
              </div>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setWalkInOpen(false)}>
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? t('creating') : t('create')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
