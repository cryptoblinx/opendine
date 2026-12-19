'use client'

import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import {
  StaffMember,
  StaffMemberCreateRequest,
  StaffMemberUpdateRequest,
  StaffShift,
  StaffShiftCreateRequest,
  StaffClockEvent,
} from '@opendine/types'
import { useAuthStore } from '@/store/auth'
import { api, getErrorMessage } from '@/lib/api'
import { toast } from '@/hooks/use-toast'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Users, Clock, CalendarDays, Plus, ShieldCheck } from 'lucide-react'
import { CorrectionsInbox } from '@/components/staff/CorrectionsInbox'
import { ItssTokens } from '@/components/staff/ItssTokens'
import { BreakTimeline } from '@/components/staff/BreakTimeline'
import { OvertimeEntry } from '@/components/staff/OvertimeEntry'
import { PinModal } from '@/components/staff/PinModal'

const STAFF_ROLES = ['manager', 'host', 'server', 'runner', 'staff'] as const

function toDatetimeLocalValue(value?: string) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return ''
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

function fromDatetimeLocalValue(value: string) {
  const parsed = new Date(value)
  return parsed.toISOString()
}

function formatDateTime(value?: string, locale?: string) {
  if (!value) return '-'
  const d = new Date(value)
  return d.toLocaleString(locale, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

interface ShiftCardProps {
  shift: StaffShift
  restaurantId: string
  locale: string
  t: ReturnType<typeof useTranslations>
  onCancel: (id: string) => void
  cancelPending: boolean
}

function ShiftCard({ shift, restaurantId, locale, t, onCancel, cancelPending }: ShiftCardProps) {
  const needsClockEvents =
    shift.status === 'completed' || shift.status === 'in_progress'

  const shiftFrom = shift.actual_clock_in_at ?? shift.scheduled_start_at
  const shiftTo = shift.actual_clock_out_at ?? shift.scheduled_end_at

  const { data: clockEvents = [] } = useQuery<StaffClockEvent[]>({
    queryKey: ['clock-events', shift.id],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/staff/${shift.staff_id}/clock-events`, {
          params: { from: shiftFrom, to: shiftTo },
        })
        .then((r) => r.data),
    enabled: needsClockEvents,
  })

  return (
    <Card>
      <CardContent className="space-y-2 pt-5">
        <div className="flex items-center justify-between">
          <p className="text-sm font-semibold">{shift.staff_member.user.full_name}</p>
          <span className="rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-700">
            {shift.status}
          </span>
        </div>
        <p className="text-xs text-muted-foreground">
          {t('scheduledPrefix')} {formatDateTime(shift.scheduled_start_at, locale)} -{' '}
          {formatDateTime(shift.scheduled_end_at, locale)}
        </p>
        <p className="text-xs text-muted-foreground">
          {t('actualPrefix')} {formatDateTime(shift.actual_clock_in_at, locale)} -{' '}
          {formatDateTime(shift.actual_clock_out_at, locale)}
        </p>
        {shift.notes && (
          <p className="text-xs text-muted-foreground">
            {t('noteLabel')}: {shift.notes}
          </p>
        )}
        {needsClockEvents && shift.actual_clock_in_at && (
          <BreakTimeline
            shiftStart={shift.actual_clock_in_at}
            shiftEnd={shift.actual_clock_out_at ?? null}
            clockEvents={clockEvents}
            breakMinutes={shift.break_minutes ?? 0}
          />
        )}
        <OvertimeEntry
          restaurantId={restaurantId}
          shiftId={shift.id}
          shiftStatus={shift.status}
          initialMinutes={shift.overtime_minutes}
          initialType={shift.overtime_type}
        />
        {shift.status === 'scheduled' && (
          <div className="pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => onCancel(shift.id)}
              disabled={cancelPending}
            >
              {t('cancelShift')}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

interface StaffCardProps {
  member: StaffMember
  restaurantId: string
  t: ReturnType<typeof useTranslations>
  tCommon: ReturnType<typeof useTranslations>
  onEdit: (member: StaffMember) => void
}

function StaffCard({ member, restaurantId, t, tCommon, onEdit }: StaffCardProps) {
  const tPin = useTranslations('compliance.pin')
  const [showPinModal, setShowPinModal] = useState(false)
  const [pinIsSet, setPinIsSet] = useState(member.has_pin)

  return (
    <>
      <Card key={member.id}>
        <CardContent className="space-y-3 pt-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-sm font-semibold">{member.user.full_name}</p>
              <p className="text-xs text-muted-foreground">{member.user.email}</p>
              <p className="text-xs text-muted-foreground">{member.user.phone || '-'}</p>
            </div>
            <span
              className={`rounded-full px-2 py-0.5 text-xs ${
                member.is_active
                  ? 'bg-emerald-100 text-emerald-700'
                  : 'bg-stone-200 text-stone-600'
              }`}
            >
              {member.is_active ? t('active') : t('inactive')}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <p className="text-xs uppercase tracking-wide text-muted-foreground">{member.role}</p>
            <Button variant="outline" size="sm" onClick={() => onEdit(member)}>
              {tCommon('edit')}
            </Button>
          </div>
          <div className="flex items-center gap-2 pt-1">
            <span
              className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                pinIsSet ? 'bg-emerald-50 text-emerald-700' : 'bg-stone-100 text-stone-500'
              }`}
            >
              {pinIsSet ? tPin('set') : tPin('notSet')}
            </span>
            <button
              onClick={() => setShowPinModal(true)}
              className="text-xs text-orange-500 hover:text-orange-600 font-medium"
            >
              {tPin('configure')}
            </button>
          </div>
        </CardContent>
      </Card>
      {showPinModal && (
        <PinModal
          restaurantId={restaurantId}
          staffId={member.id}
          staffName={member.user.full_name}
          onSuccess={() => {
            setPinIsSet(true)
            setShowPinModal(false)
          }}
          onClose={() => setShowPinModal(false)}
        />
      )}
    </>
  )
}

export default function StaffPage() {
  const { user } = useAuthStore()
  const qc = useQueryClient()
  const t = useTranslations('staff')
  const tCommon = useTranslations('common')
  const locale = useLocale()

  const [createStaffOpen, setCreateStaffOpen] = useState(false)
  const [createShiftOpen, setCreateShiftOpen] = useState(false)
  const [editingStaff, setEditingStaff] = useState<StaffMember | null>(null)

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
  // Time records (clock-ins, breaks, corrections) are always available.
  const timeRecords = true

  const { data: staff = [], isLoading: staffLoading } = useQuery<StaffMember[]>({
    queryKey: ['staff', restaurantId],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/staff`, { params: { include_inactive: true } })
        .then((r) => r.data),
    enabled: !!restaurantId,
  })

  const range = useMemo(() => {
    const from = new Date()
    from.setHours(0, 0, 0, 0)
    const to = new Date(from)
    to.setDate(to.getDate() + 7)
    to.setHours(23, 59, 59, 999)
    return { from: from.toISOString(), to: to.toISOString() }
  }, [])

  const { data: shifts = [], isLoading: shiftsLoading } = useQuery<StaffShift[]>({
    queryKey: ['staff-shifts', restaurantId, range.from, range.to],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/shifts`, {
          params: { from: range.from, to: range.to },
        })
        .then((r) => r.data),
    enabled: !!restaurantId && timeRecords,
  })

  const { data: activeShifts = [], isLoading: activeShiftsLoading } = useQuery<StaffShift[]>({
    queryKey: ['active-staff-shifts', restaurantId],
    queryFn: () => api.get(`/restaurants/${restaurantId}/shifts/active`).then((r) => r.data),
    enabled: !!restaurantId && timeRecords,
    refetchInterval: 30000,
  })

  const createStaffForm = useForm<StaffMemberCreateRequest>({
    defaultValues: { role: 'staff' },
  })
  const editStaffForm = useForm<StaffMemberUpdateRequest>()
  const createShiftForm = useForm<StaffShiftCreateRequest>()

  const refreshStaffOps = () => {
    qc.invalidateQueries({ queryKey: ['staff'] })
    qc.invalidateQueries({ queryKey: ['staff-shifts'] })
    qc.invalidateQueries({ queryKey: ['active-staff-shifts'] })
  }

  const createStaffMutation = useMutation({
    mutationFn: (data: StaffMemberCreateRequest) =>
      api.post(`/restaurants/${restaurantId}/staff`, data),
    onSuccess: () => {
      refreshStaffOps()
      setCreateStaffOpen(false)
      createStaffForm.reset({ role: 'staff' })
      toast({ title: t('memberCreated') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const updateStaffMutation = useMutation({
    mutationFn: ({ staffId, data }: { staffId: string; data: StaffMemberUpdateRequest }) =>
      api.patch(`/restaurants/${restaurantId}/staff/${staffId}`, data),
    onSuccess: () => {
      refreshStaffOps()
      setEditingStaff(null)
      editStaffForm.reset()
      toast({ title: t('memberUpdated') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const createShiftMutation = useMutation({
    mutationFn: (data: StaffShiftCreateRequest) => api.post(`/restaurants/${restaurantId}/shifts`, data),
    onSuccess: () => {
      refreshStaffOps()
      setCreateShiftOpen(false)
      createShiftForm.reset()
      toast({ title: t('shiftCreated') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const cancelShiftMutation = useMutation({
    mutationFn: (shiftId: string) => api.delete(`/restaurants/${restaurantId}/shifts/${shiftId}`),
    onSuccess: () => {
      refreshStaffOps()
      toast({ title: t('shiftCancelled') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const clockInMutation = useMutation({
    mutationFn: (staffId: string) => api.post(`/restaurants/${restaurantId}/staff/${staffId}/clock-in`, {}),
    onSuccess: () => {
      refreshStaffOps()
      toast({ title: t('clockInSuccess') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const clockOutMutation = useMutation({
    mutationFn: (staffId: string) => api.post(`/restaurants/${restaurantId}/staff/${staffId}/clock-out`, {}),
    onSuccess: () => {
      refreshStaffOps()
      toast({ title: t('clockOutSuccess') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const activeStaff = useMemo(() => staff.filter((m) => m.is_active), [staff])
  const activeShiftByStaff = useMemo(
    () => new Map(activeShifts.map((s) => [s.staff_id, s])),
    [activeShifts]
  )

  function openEditStaff(member: StaffMember) {
    setEditingStaff(member)
    editStaffForm.reset({
      full_name: member.user.full_name,
      phone: member.user.phone ?? '',
      role: member.role,
      is_active: member.is_active,
    })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </div>

      {!hasRestaurant && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      )}

      <Tabs defaultValue="team" className="space-y-4">
        <TabsList>
          <TabsTrigger value="team" className="gap-1.5">
            <Users className="h-4 w-4" />
            {t('tabTeam')}
          </TabsTrigger>
          {timeRecords && (
            <>
              <TabsTrigger value="shifts" className="gap-1.5">
                <CalendarDays className="h-4 w-4" />
                {t('tabShifts')}
              </TabsTrigger>
              <TabsTrigger value="clock" className="gap-1.5">
                <Clock className="h-4 w-4" />
                {t('tabClock')}
              </TabsTrigger>
              <TabsTrigger value="cumplimiento" className="gap-1.5">
                <ShieldCheck className="h-4 w-4" />
                {t('tabCompliance')}
              </TabsTrigger>
            </>
          )}
        </TabsList>

        <TabsContent value="team" className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setCreateStaffOpen(true)} disabled={!hasRestaurant}>
              <Plus className="me-1.5 h-4 w-4" />
              {t('addMember')}
            </Button>
          </div>

          {staffLoading ? (
            <div className="grid gap-3 sm:grid-cols-2">
              {[1, 2, 3].map((n) => (
                <Skeleton key={n} className="h-28 rounded-xl" />
              ))}
            </div>
          ) : staff.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                {t('noMembers')}
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {staff.map((member) => (
                <StaffCard
                  key={member.id}
                  member={member}
                  restaurantId={restaurantId!}
                  t={t}
                  tCommon={tCommon}
                  onEdit={openEditStaff}
                />
              ))}
            </div>
          )}
        </TabsContent>

        {timeRecords && (
          <>
        <TabsContent value="shifts" className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setCreateShiftOpen(true)} disabled={!hasRestaurant || activeStaff.length === 0}>
              <Plus className="me-1.5 h-4 w-4" />
              {t('newShift')}
            </Button>
          </div>

          {shiftsLoading ? (
            <div className="grid gap-3 sm:grid-cols-2">
              {[1, 2, 3].map((n) => (
                <Skeleton key={n} className="h-32 rounded-xl" />
              ))}
            </div>
          ) : shifts.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">
                {t('noShifts')}
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {shifts.map((shift) => (
                <ShiftCard
                  key={shift.id}
                  shift={shift}
                  restaurantId={restaurantId!}
                  locale={locale}
                  t={t}
                  onCancel={(id) => cancelShiftMutation.mutate(id)}
                  cancelPending={cancelShiftMutation.isPending}
                />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="clock" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{t('activeNow')}</CardTitle>
            </CardHeader>
            <CardContent>
              {activeShiftsLoading ? (
                <div className="space-y-2">
                  <Skeleton className="h-8 w-full" />
                  <Skeleton className="h-8 w-full" />
                </div>
              ) : activeShifts.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t('noActiveShifts')}</p>
              ) : (
                <div className="space-y-2">
                  {activeShifts.map((shift) => (
                    <div
                      key={shift.id}
                      className="flex items-center justify-between rounded-md border px-3 py-2 text-sm"
                    >
                      <div>
                        <p className="font-medium">{shift.staff_member.user.full_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {t('clockInAt')} {formatDateTime(shift.actual_clock_in_at, locale)}
                        </p>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => clockOutMutation.mutate(shift.staff_id)}
                        disabled={clockOutMutation.isPending}
                      >
                        {t('clockOut')}
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">{t('quickActions')}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {activeStaff.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t('noActiveStaff')}</p>
              ) : (
                activeStaff.map((member) => {
                  const onShift = activeShiftByStaff.has(member.id)
                  return (
                    <div
                      key={member.id}
                      className="flex items-center justify-between rounded-md border px-3 py-2 text-sm"
                    >
                      <div>
                        <p className="font-medium">{member.user.full_name}</p>
                        <p className="text-xs text-muted-foreground">{member.role}</p>
                      </div>
                      {onShift ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => clockOutMutation.mutate(member.id)}
                          disabled={clockOutMutation.isPending}
                        >
                          {t('clockOut')}
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          onClick={() => clockInMutation.mutate(member.id)}
                          disabled={clockInMutation.isPending}
                        >
                          {t('clockIn')}
                        </Button>
                      )}
                    </div>
                  )
                })
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="cumplimiento">
          {restaurantId && (
            <>
              <CorrectionsInbox restaurantId={restaurantId} />
              <ItssTokens restaurantId={restaurantId} />
            </>
          )}
        </TabsContent>
          </>
        )}
      </Tabs>

      <Dialog open={createStaffOpen} onOpenChange={setCreateStaffOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t('addMember')}</DialogTitle>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={createStaffForm.handleSubmit((data) => createStaffMutation.mutate(data))}
          >
            <div className="space-y-1.5">
              <Label>{tCommon('email')}</Label>
              <Input type="email" {...createStaffForm.register('email', { required: true })} />
            </div>
            <div className="space-y-1.5">
              <Label>{t('name')}</Label>
              <Input {...createStaffForm.register('full_name', { required: true })} />
            </div>
            <div className="space-y-1.5">
              <Label>{t('phone')}</Label>
              <Input {...createStaffForm.register('phone')} />
            </div>
            <div className="space-y-1.5">
              <Label>{t('role')}</Label>
              <select
                {...createStaffForm.register('role', { required: true })}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {STAFF_ROLES.map((role) => (
                  <option key={role} value={role}>
                    {role}
                  </option>
                ))}
              </select>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCreateStaffOpen(false)}>
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={createStaffMutation.isPending}>
                {createStaffMutation.isPending ? tCommon('saving') : tCommon('create')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!editingStaff}
        onOpenChange={(open) => {
          if (!open) {
            setEditingStaff(null)
            editStaffForm.reset()
          }
        }}
      >
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t('editMember')}</DialogTitle>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={editStaffForm.handleSubmit((data) => {
              if (!editingStaff) return
              const normalized: StaffMemberUpdateRequest = {
                ...data,
                is_active:
                  typeof data.is_active === 'boolean'
                    ? data.is_active
                    : data.is_active === undefined
                    ? undefined
                    : String(data.is_active) === 'true',
              }
              updateStaffMutation.mutate({ staffId: editingStaff.id, data: normalized })
            })}
          >
            <div className="space-y-1.5">
              <Label>{t('name')}</Label>
              <Input {...editStaffForm.register('full_name')} />
            </div>
            <div className="space-y-1.5">
              <Label>{t('phone')}</Label>
              <Input {...editStaffForm.register('phone')} />
            </div>
            <div className="space-y-1.5">
              <Label>{t('role')}</Label>
              <select
                {...editStaffForm.register('role')}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {STAFF_ROLES.map((role) => (
                  <option key={role} value={role}>
                    {role}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <Label>{t('status')}</Label>
              <select
                {...editStaffForm.register('is_active', {
                  setValueAs: (value) =>
                    value === '' || value === undefined ? undefined : String(value) === 'true',
                })}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="true">{t('active')}</option>
                <option value="false">{t('inactive')}</option>
              </select>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setEditingStaff(null)
                  editStaffForm.reset()
                }}
              >
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={updateStaffMutation.isPending}>
                {updateStaffMutation.isPending ? tCommon('saving') : tCommon('save')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={createShiftOpen} onOpenChange={setCreateShiftOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t('newShift')}</DialogTitle>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={createShiftForm.handleSubmit((data) => {
              const payload: StaffShiftCreateRequest = {
                staff_id: data.staff_id,
                scheduled_start_at: fromDatetimeLocalValue(String(data.scheduled_start_at)),
                scheduled_end_at: fromDatetimeLocalValue(String(data.scheduled_end_at)),
                notes: data.notes,
              }
              createShiftMutation.mutate(payload)
            })}
          >
            <div className="space-y-1.5">
              <Label>{t('member')}</Label>
              <select
                {...createShiftForm.register('staff_id', { required: true })}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="">{t('selectMember')}</option>
                {activeStaff.map((member) => (
                  <option key={member.id} value={member.id}>
                    {member.user.full_name} ({member.role})
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <Label>{t('scheduledStart')}</Label>
              <Input
                type="datetime-local"
                defaultValue={toDatetimeLocalValue(new Date().toISOString())}
                {...createShiftForm.register('scheduled_start_at', { required: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t('scheduledEnd')}</Label>
              <Input
                type="datetime-local"
                defaultValue={toDatetimeLocalValue(new Date(Date.now() + 4 * 3600 * 1000).toISOString())}
                {...createShiftForm.register('scheduled_end_at', { required: true })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>{t('noteLabel')}</Label>
              <Input {...createShiftForm.register('notes')} />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCreateShiftOpen(false)}>
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={createShiftMutation.isPending}>
                {createShiftMutation.isPending ? tCommon('saving') : tCommon('create')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
