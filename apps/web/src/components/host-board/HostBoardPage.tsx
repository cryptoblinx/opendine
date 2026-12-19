'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'
import { CalendarClock } from 'lucide-react'
import { StaffMember } from '@opendine/types'

import { toast } from '@/hooks/use-toast'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { AvailabilityInspectorDrawer } from './AvailabilityInspectorDrawer'
import { AutoAssignBar } from './AutoAssignBar'
import { shouldAutoAssign, type AutoAssignResult } from './autoAssign'

const AUTO_ASSIGN_TIMEOUT_MS = 30_000
import { AvailabilityTimeline } from './AvailabilityTimeline'
import { FloorScheduleGrid } from './FloorScheduleGrid'
import { HostBoardToolbar } from './HostBoardToolbar'
import { ManualAssignmentModal } from './ManualAssignmentModal'
import type {
  HostBoardDataResponse,
  HostBoardMovePayload,
  HostBoardReservationSummary,
  HostBoardSlot,
  HostBoardTableSummary,
  HostService,
} from './types'

type InspectorMode = 'slot' | 'reservation' | 'table' | null

function todayIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function HostBoardPage() {
  const router = useRouter()
  const qc = useQueryClient()
  const { user } = useAuthStore()
  const t = useTranslations('hostBoard')

  const svcLbl = (svc?: HostService | null) =>
    ({ all: t('serviceAll'), lunch: t('serviceLunch'), dinner: t('serviceDinner') } as Record<string, string>)[svc ?? ''] ?? t('serviceNone')

  const [date, setDate] = useState(todayIso())
  const [service, setService] = useState<HostService>('all')
  const [partySizeFilter, setPartySizeFilter] = useState('')
  const [zoneFilter, setZoneFilter] = useState('')

  const [inspectorMode, setInspectorMode] = useState<InspectorMode>(null)
  const [selectedSlotTime, setSelectedSlotTime] = useState<string | null>(null)
  const [selectedReservationId, setSelectedReservationId] = useState<string | null>(null)
  const [selectedTableId, setSelectedTableId] = useState<string | null>(null)
  const [moveModalReservationId, setMoveModalReservationId] = useState<string | null>(null)
  const [moveError, setMoveError] = useState<string | null>(null)

  const { data: restaurants } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((res) => res.data),
    enabled: !!user,
  })
  const restaurantId: string | undefined = restaurants?.[0]?.id
  const hasRestaurant = !!restaurantId

  const boardQuery = useQuery<HostBoardDataResponse>({
    queryKey: ['host-board', restaurantId, date, service, partySizeFilter, zoneFilter],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/host-board`, {
          params: {
            date,
            service,
            party_size: partySizeFilter ? Number(partySizeFilter) : undefined,
            zone: zoneFilter || undefined,
          },
        })
        .then((res) => res.data),
    enabled: !!restaurantId,
    staleTime: 10_000,
  })

  const staffQuery = useQuery<StaffMember[]>({
    queryKey: ['host-board-staff', restaurantId],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/staff`, { params: { include_inactive: false } })
        .then((res) => res.data),
    enabled: !!restaurantId,
    staleTime: 30_000,
  })

  const boardData = boardQuery.data
  const boardMetrics = useMemo(() => {
    if (!boardData) return null
    const slotSummary = boardData.slots.reduce(
      (acc, slot) => {
        acc[slot.state] += 1
        return acc
      },
      { available: 0, limited: 0, full: 0, closed: 0 }
    )
    const tableSummary = boardData.tables.reduce(
      (acc, table) => {
        acc[table.current_state] += 1
        return acc
      },
      { free: 0, reserved: 0, session_open: 0, session_blocked: 0, inactive: 0 }
    )
    const assignedCount = boardData.tables.filter((table) => !!table.assigned_server_id).length
    const unassignedCount = boardData.tables.length - assignedCount
    return { slotSummary, tableSummary, assignedCount, unassignedCount }
  }, [boardData])

  useEffect(() => {
    if (!boardData?.slots?.length) return
    const stillExists = selectedSlotTime
      ? boardData.slots.some((slot) => slot.time === selectedSlotTime)
      : false
    if (stillExists) return
    const fallback = boardData.slots.find((slot) => slot.state !== 'closed') ?? boardData.slots[0]
    setSelectedSlotTime(fallback?.time ?? null)
  }, [boardData?.slots, selectedSlotTime])

  useEffect(() => {
    if (inspectorMode === null && selectedSlotTime) {
      setInspectorMode('slot')
    }
  }, [inspectorMode, selectedSlotTime])

  const selectedSlot: HostBoardSlot | null = useMemo(() => {
    if (!boardData || !selectedSlotTime) return null
    return boardData.slots.find((slot) => slot.time === selectedSlotTime) ?? null
  }, [boardData, selectedSlotTime])

  const selectedReservation: HostBoardReservationSummary | null = useMemo(() => {
    if (!boardData || !selectedReservationId) return null
    return boardData.reservations.find((reservation) => reservation.id === selectedReservationId) ?? null
  }, [boardData, selectedReservationId])

  const selectedTable: HostBoardTableSummary | null = useMemo(() => {
    if (!boardData || !selectedTableId) return null
    return boardData.tables.find((table) => table.id === selectedTableId) ?? null
  }, [boardData, selectedTableId])

  const moveModalReservation = useMemo(() => {
    if (!boardData || !moveModalReservationId) return null
    return boardData.reservations.find((reservation) => reservation.id === moveModalReservationId) ?? null
  }, [boardData, moveModalReservationId])

  const inspectionPartySize = Number(partySizeFilter) || selectedReservation?.party_size || 2

  const slotInspectionQuery = useQuery({
    queryKey: [
      'host-board-slot-inspection',
      restaurantId,
      date,
      selectedSlotTime,
      inspectionPartySize,
      zoneFilter,
      inspectorMode,
    ],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/host-board/inspect`, {
          params: {
            date,
            time: selectedSlotTime,
            party_size: inspectionPartySize,
            zone: zoneFilter || undefined,
          },
        })
        .then((res) => res.data),
    enabled: !!restaurantId && !!selectedSlotTime && inspectorMode === 'slot',
    staleTime: 5_000,
  })

  const reservationStatusMutation = useMutation({
    mutationFn: ({ reservationId, status }: { reservationId: string; status: string }) =>
      api.patch(`/reservations/${reservationId}`, { status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['host-board'] })
      qc.invalidateQueries({ queryKey: ['reservations'] })
      toast({ title: t('reservationUpdated') })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const moveReservationMutation = useMutation({
    mutationFn: ({
      reservationId,
      payload,
    }: {
      reservationId: string
      payload: HostBoardMovePayload
    }) =>
      api.post(`/restaurants/${restaurantId}/host-board/reservations/${reservationId}/move`, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['host-board'] })
      qc.invalidateQueries({ queryKey: ['reservations'] })
      toast({ title: t('reservationMoved') })
      setMoveError(null)
      setMoveModalReservationId(null)
    },
    onError: (error) => {
      const message = getErrorMessage(error)
      setMoveError(message)
      toast({ title: message, variant: 'destructive' })
    },
  })

  const tableAssignmentMutation = useMutation({
    mutationFn: ({
      tableId,
      staffId,
    }: {
      tableId: string
      staffId: string
    }) =>
      api.put(`/restaurants/${restaurantId}/host-board/tables/${tableId}/assignment`, {
        assignment_date: date,
        service,
        staff_id: staffId,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['host-board'] })
      toast({ title: t('assignmentSaved', { service: svcLbl(service) }) })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const clearAssignmentMutation = useMutation({
    mutationFn: ({ tableId }: { tableId: string }) =>
      api.delete(`/restaurants/${restaurantId}/host-board/tables/${tableId}/assignment`, {
        params: { date, service },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['host-board'] })
      toast({ title: t('assignmentCleared', { service: svcLbl(service) }) })
    },
    onError: (error) => toast({ title: getErrorMessage(error), variant: 'destructive' }),
  })

  const autoAssignTried = useRef(new Set<string>())
  const [noShiftsKey, setNoShiftsKey] = useState<string | null>(null)
  const autoAssignKey = `${date}|${service}`

  const autoAssignMutation = useMutation({
    mutationFn: (mode: 'if_empty' | 'redo') =>
      api
        .post<AutoAssignResult>(
          `/restaurants/${restaurantId}/host-board/auto-assign`,
          { date, service, mode },
          // Claude may take up to 20 s on the server; the default is 15 s.
          { timeout: AUTO_ASSIGN_TIMEOUT_MS }
        )
        .then((res) => res.data),
    onSuccess: (result) => {
      qc.invalidateQueries({ queryKey: ['host-board'] })
      setNoShiftsKey(result.reason === 'no_servers_on_shift' ? autoAssignKey : null)
      if (result.method !== 'none') {
        const servers = new Set(result.assignments.map((a) => a.staff_id)).size
        toast({
          title: t('autoAssignDone', { count: result.assignments.length, servers }),
        })
      }
    },
    onError: (error) => {
      // The server may still have written the split: show what is there.
      qc.invalidateQueries({ queryKey: ['host-board'] })
      toast({ title: getErrorMessage(error), variant: 'destructive' })
    },
  })

  const { isPending: autoAssignPending, mutate: runAutoAssign } = autoAssignMutation

  useEffect(() => {
    if (!boardData || !boardMetrics || autoAssignPending) return
    const check = {
      available: !!boardData.auto_assign_available,
      service,
      assignedCount: boardMetrics.assignedCount,
      alreadyTried: autoAssignTried.current.has(autoAssignKey),
    }
    if (!shouldAutoAssign(check)) return
    autoAssignTried.current.add(autoAssignKey)
    runAutoAssign('if_empty')
  }, [boardData, boardMetrics, service, autoAssignKey, autoAssignPending, runAutoAssign])

  function handleSelectSlot(slot: HostBoardSlot) {
    setSelectedSlotTime(slot.time)
    setSelectedReservationId(null)
    setSelectedTableId(null)
    setInspectorMode('slot')
  }

  function handleSelectReservation(reservation: HostBoardReservationSummary) {
    setSelectedReservationId(reservation.id)
    setSelectedTableId(reservation.table_id ?? null)
    setSelectedSlotTime(reservation.reservation_start.slice(0, 5))
    setInspectorMode('reservation')
  }

  function handleSelectTable(table: HostBoardTableSummary) {
    setSelectedTableId(table.id)
    setSelectedReservationId(null)
    setInspectorMode('table')
  }

  async function handleMoveReservation(payload: HostBoardMovePayload) {
    if (!moveModalReservation) return
    setMoveError(null)
    await moveReservationMutation.mutateAsync({
      reservationId: moveModalReservation.id,
      payload,
    })
  }

  const assignableServers = useMemo(() => {
    return (staffQuery.data ?? [])
      .filter((staff) => staff.is_active && (staff.role === 'server' || staff.role === 'manager'))
      .map((staff) => ({
        id: staff.id,
        full_name: staff.user.full_name,
        role: staff.role,
      }))
      .sort((a, b) => a.full_name.localeCompare(b.full_name))
  }, [staffQuery.data])

  async function handleAssignServer(table: HostBoardTableSummary, staffId: string) {
    await tableAssignmentMutation.mutateAsync({ tableId: table.id, staffId })
  }

  async function handleClearServer(table: HostBoardTableSummary) {
    await clearAssignmentMutation.mutateAsync({ tableId: table.id })
  }

  if (!hasRestaurant) {
    return (
      <Card>
        <CardContent className="py-10 text-center text-sm text-muted-foreground">
          {t('noRestaurant')}
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-col gap-1">
        <h1 className="text-2xl font-bold tracking-tight">Host Board</h1>
        <p className="text-sm text-muted-foreground">{t('subtitle')}</p>
      </header>

      <HostBoardToolbar
        date={date}
        service={service}
        partySizeFilter={partySizeFilter}
        zoneFilter={zoneFilter}
        sections={boardData?.sections ?? []}
        serviceWindows={boardData?.services ?? []}
        waitlistCount={boardData?.waitlist_count ?? 0}
        onDateChange={(value) => setDate(value)}
        onServiceChange={(value) => setService(value)}
        onPartySizeChange={(value) => setPartySizeFilter(value)}
        onZoneChange={(value) => setZoneFilter(value)}
        onResetFilters={() => {
          setPartySizeFilter('')
          setZoneFilter('')
        }}
        onNewReservation={() => router.push('/reservations')}
        onViewWaitlist={() => router.push('/waitlist')}
      />

      {boardMetrics && (
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg border bg-emerald-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
              {t('metricSlotsHealth')}
            </p>
            <p className="mt-1 text-sm text-emerald-900">
              {t('metricSlotsAvailLimited', {
                available: boardMetrics.slotSummary.available,
                limited: boardMetrics.slotSummary.limited,
              })}
            </p>
            <p className="text-xs text-emerald-700">
              {t('metricSlotsFullClosed', {
                full: boardMetrics.slotSummary.full,
                closed: boardMetrics.slotSummary.closed,
              })}
            </p>
          </div>
          <div className="rounded-lg border bg-blue-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-blue-800">
              {t('metricTableState')}
            </p>
            <p className="mt-1 text-sm text-blue-900">
              {t('metricTablesFreeBusy', {
                free: boardMetrics.tableSummary.free,
                reserved: boardMetrics.tableSummary.reserved,
              })}
            </p>
            <p className="text-xs text-blue-700">
              {t('metricTablesActiveBlocked', {
                active: boardMetrics.tableSummary.session_open,
                blocked: boardMetrics.tableSummary.session_blocked,
              })}
            </p>
          </div>
          <div className="rounded-lg border bg-amber-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-amber-800">
              {t('metricOperation')}
            </p>
            <p className="mt-1 text-sm text-amber-900">
              {t('metricReservationsVisible', { count: boardData?.reservations.length ?? 0 })}
            </p>
            <p className="text-xs text-amber-700">
              {t('metricWaitlist', { count: boardData?.waitlist_count ?? 0 })}
            </p>
          </div>
          <div className="rounded-lg border bg-violet-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-violet-800">
              {t('metricFloorCoverage')}
            </p>
            <p className="mt-1 text-sm text-violet-900">
              {t('metricTablesAssigned', {
                assigned: boardMetrics.assignedCount,
                unassigned: boardMetrics.unassignedCount,
              })}
            </p>
            <p className="text-xs text-violet-700">
              {t('metricServiceVisible', { service: svcLbl(service) })}
            </p>
          </div>
        </div>
      )}

      {boardQuery.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-80 w-full rounded-xl" />
        </div>
      ) : boardQuery.isError ? (
        <Card className="border-destructive/30">
          <CardContent className="py-8 text-sm text-destructive">
            {t('boardLoadError')} {getErrorMessage(boardQuery.error)}
          </CardContent>
        </Card>
      ) : boardData ? (
        <>
          {boardData.auto_assign_available && (
            <AutoAssignBar
              service={service}
              noShifts={noShiftsKey === autoAssignKey}
              pending={autoAssignPending}
              onRedo={() => runAutoAssign('redo')}
            />
          )}

          <AvailabilityTimeline
            slots={boardData.slots}
            selectedTime={selectedSlotTime}
            onSelectSlot={handleSelectSlot}
          />

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
            <FloorScheduleGrid
              sections={boardData.sections}
              slots={boardData.slots}
              slotIntervalMinutes={boardData.slot_interval_minutes}
              selectedSlotTime={selectedSlotTime}
              tables={boardData.tables}
              reservations={boardData.reservations}
              sessions={boardData.sessions}
              selectedReservationId={selectedReservationId}
              selectedTableId={selectedTableId}
              onSelectSlot={handleSelectSlot}
              onSelectReservation={handleSelectReservation}
              onSelectTable={handleSelectTable}
              autoAssignAvailable={!!boardData.auto_assign_available}
            />

            <AvailabilityInspectorDrawer
              mode={inspectorMode}
              selectedSlot={selectedSlot}
              selectedReservation={selectedReservation}
              selectedTable={selectedTable}
              inspection={slotInspectionQuery.data}
              inspectionLoading={slotInspectionQuery.isLoading}
              slotPartySize={inspectionPartySize}
              actionLoading={reservationStatusMutation.isPending}
              assignmentDate={date}
              assignmentService={service}
              assignableServers={assignableServers}
              assignmentUpdating={
                tableAssignmentMutation.isPending || clearAssignmentMutation.isPending
              }
              onOpenMoveModal={(reservation) => {
                setMoveError(null)
                setMoveModalReservationId(reservation.id)
              }}
              onReservationStatus={(reservation, status) =>
                reservationStatusMutation.mutate({ reservationId: reservation.id, status })
              }
              onAssignServer={handleAssignServer}
              onClearServer={handleClearServer}
              onJumpToSlot={(time) => {
                const matched = boardData.slots.find((slot) => slot.time === time)
                if (matched) handleSelectSlot(matched)
              }}
            />
          </div>
        </>
      ) : (
        <Card>
          <CardContent className="py-8 text-sm text-muted-foreground">
            <div className="flex items-center gap-2">
              <CalendarClock className="h-4 w-4" />
              {t('noData')}
            </div>
          </CardContent>
        </Card>
      )}

      <ManualAssignmentModal
        open={!!moveModalReservation}
        restaurantId={restaurantId}
        reservation={moveModalReservation}
        defaultDate={date}
        zoneFilter={zoneFilter || undefined}
        tables={boardData?.tables ?? []}
        submitPending={moveReservationMutation.isPending}
        submitError={moveError}
        onOpenChange={(open) => {
          if (!open) {
            setMoveModalReservationId(null)
            setMoveError(null)
          }
        }}
        onSubmit={handleMoveReservation}
      />
    </div>
  )
}
