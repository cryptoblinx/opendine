'use client'

import { useEffect, useMemo, useState } from 'react'
import {
  ArrowRightLeft,
  CheckCheck,
  CircleOff,
  Clock3,
  Users,
} from 'lucide-react'
import { useTranslations } from 'next-intl'
import { ZONE_LABEL_KEY, type DinerZone } from '@/lib/dinerZones'

import { Button } from '@/components/ui/button'
import type {
  HostBoardInspectionResponse,
  HostBoardReservationSummary,
  HostService,
  HostBoardSlot,
  HostBoardTableSummary,
} from './types'
import { tableStateClass } from './utils'

type InspectorMode = 'slot' | 'reservation' | 'table' | null

interface AvailabilityInspectorDrawerProps {
  mode: InspectorMode
  selectedSlot?: HostBoardSlot | null
  selectedReservation?: HostBoardReservationSummary | null
  selectedTable?: HostBoardTableSummary | null
  inspection?: HostBoardInspectionResponse | null
  inspectionLoading?: boolean
  slotPartySize: number
  actionLoading?: boolean
  assignmentDate: string
  assignmentService: HostService
  assignableServers: Array<{
    id: string
    full_name: string
    role: string
  }>
  assignmentUpdating?: boolean
  onOpenMoveModal: (reservation: HostBoardReservationSummary) => void
  onReservationStatus: (reservation: HostBoardReservationSummary, status: string) => void
  onAssignServer: (table: HostBoardTableSummary, staffId: string) => void
  onClearServer: (table: HostBoardTableSummary) => void
  onJumpToSlot: (time: string) => void
}

function slotStateBadge(state: string): string {
  if (state === 'available') return 'bg-emerald-100 text-emerald-800'
  if (state === 'limited') return 'bg-amber-100 text-amber-800'
  if (state === 'full') return 'bg-rose-100 text-rose-800'
  return 'bg-stone-200 text-stone-700'
}

export function AvailabilityInspectorDrawer({
  mode,
  selectedSlot,
  selectedReservation,
  selectedTable,
  inspection,
  inspectionLoading,
  slotPartySize,
  actionLoading,
  assignmentDate,
  assignmentService,
  assignableServers,
  assignmentUpdating,
  onOpenMoveModal,
  onReservationStatus,
  onAssignServer,
  onClearServer,
  onJumpToSlot,
}: AvailabilityInspectorDrawerProps) {
  const t = useTranslations('hostBoard')
  const [selectedStaffId, setSelectedStaffId] = useState('')

  const slotLbl = (state: string) =>
    ({ available: t('slotStateAvailable'), limited: t('slotStateLimited'), full: t('slotStateFull'), closed: t('slotStateClosed') } as Record<string, string>)[state] ?? state

  const tableLbl = (state: string) =>
    ({ free: t('tableStateFree'), reserved: t('tableStateReserved'), session_open: t('tableStateSessionOpen'), session_blocked: t('tableStateSessionBlocked'), inactive: t('tableStateInactive') } as Record<string, string>)[state] ?? state

  const svcLbl = (svc?: HostService | null) =>
    ({ all: t('serviceAll'), lunch: t('serviceLunch'), dinner: t('serviceDinner') } as Record<string, string>)[svc ?? ''] ?? t('serviceNone')

  const zoneLbl = (zone?: string | null) =>
    ({ indoor: t('zoneIndoor'), outdoor: t('zoneOutdoor'), terrace: t('zoneTerrace'), bar: t('zoneBar'), private: t('zonePrivate'), other: t('zoneOther'), __none__: t('zoneNone') } as Record<string, string>)[zone ?? '__none__'] ?? (zone ?? t('zoneNone'))

  const blockedReasonLbl = (reason: string) => {
    if (reason === 'blocked_by_active_session') return t('inspectorBlockedBySession')
    if (reason === 'occupied_by_active_session') return t('inspectorOccupiedBySession')
    if (reason === 'occupied_by_reservation') return t('inspectorOccupiedByReservation')
    return reason
  }

  useEffect(() => {
    if (!selectedTable) {
      setSelectedStaffId('')
      return
    }
    setSelectedStaffId(selectedTable.assigned_server_id ?? '')
  }, [selectedTable])

  const selectedStaffLabel = useMemo(() => {
    if (!selectedTable?.assigned_server_id) return null
    const found = assignableServers.find((staff) => staff.id === selectedTable.assigned_server_id)
    return found ? `${found.full_name} (${found.role})` : selectedTable.assigned_server
  }, [assignableServers, selectedTable?.assigned_server, selectedTable?.assigned_server_id])

  const selectedStaffDirty = useMemo(() => {
    if (!selectedTable) return false
    return (selectedStaffId || '') !== (selectedTable.assigned_server_id ?? '')
  }, [selectedStaffId, selectedTable])

  return (
    <aside className="rounded-xl border bg-card p-4 lg:sticky lg:top-6">
      <h3 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        {t('inspectorTitle')}
      </h3>

      {mode === null && (
        <div className="mt-4 rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
          {t('inspectorEmpty')}
        </div>
      )}

      {mode === 'slot' && selectedSlot && (
        <div className="mt-4 space-y-3">
          <div className="rounded-lg border p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm font-semibold">{t('inspectorSlotLabel', { time: selectedSlot.time })}</p>
              <span
                className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ${slotStateBadge(selectedSlot.state)}`}
              >
                {slotLbl(selectedSlot.state)}
              </span>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {t('inspectorPartyQueried', { count: slotPartySize })}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {t('inspectorSlotBlocks', {
                reservations: selectedSlot.blocked_by_reservations,
                sessions: selectedSlot.blocked_by_sessions,
              })}
            </p>
            {selectedSlot.reason && (
              <p className="mt-1 text-xs text-muted-foreground">{selectedSlot.reason}</p>
            )}
          </div>

          {inspectionLoading ? (
            <p className="text-sm text-muted-foreground">{t('inspectorCalculating')}</p>
          ) : inspection ? (
            <>
              <div className="rounded-lg border p-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {t('inspectorRecommended')}
                </p>
                {inspection.recommended_tables.length === 0 ? (
                  <p className="mt-1 text-sm text-muted-foreground">{t('inspectorNoFreeTables')}</p>
                ) : (
                  <ul className="mt-2 space-y-1 text-sm">
                    {inspection.recommended_tables.map((table) => (
                      <li key={table.id}>
                        {table.name} - {table.min_capacity}-{table.max_capacity}p -{' '}
                        {zoneLbl(table.zone)}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {inspection.blocked_tables.length > 0 && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-rose-800">
                    {t('inspectorBlockedTables')}
                  </p>
                  <ul className="mt-2 space-y-1 text-xs text-rose-900">
                    {inspection.blocked_tables.map((blocked) => (
                      <li key={`${blocked.table_id}-${blocked.reason}`}>
                        {blocked.table_name}: {blockedReasonLbl(blocked.reason)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="rounded-lg border p-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {t('inspectorAltTimes')}
                </p>
                {inspection.alternative_times.length === 0 ? (
                  <p className="mt-1 text-sm text-muted-foreground">{t('inspectorNoAltTimes')}</p>
                ) : (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {inspection.alternative_times.map((time) => (
                      <button
                        key={time}
                        type="button"
                        onClick={() => onJumpToSlot(time)}
                        className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium hover:bg-primary/10"
                      >
                        {time}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>
      )}

      {mode === 'reservation' && selectedReservation && (
        <div className="mt-4 space-y-3">
          <div>
            <p className="text-sm font-semibold">
              {selectedReservation.guest_name ?? t('inspectorGuest')} - {selectedReservation.party_size}p
            </p>
            <p className="text-xs text-muted-foreground">
              {selectedReservation.reservation_start} - {selectedReservation.reservation_end}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {selectedReservation.table_id ?? t('inspectorTableUnassigned')} — {selectedReservation.status}
            </p>
            {selectedReservation.requested_zone && selectedReservation.requested_zone in ZONE_LABEL_KEY ? (
              <p className="mt-1 text-xs font-medium">
                {t('requestedZone', {
                  zone: t(ZONE_LABEL_KEY[selectedReservation.requested_zone as DinerZone]),
                })}
              </p>
            ) : null}
          </div>

          <div className="grid gap-2">
            <Button
              variant="outline"
              className="justify-start gap-2"
              onClick={() => onOpenMoveModal(selectedReservation)}
            >
              <ArrowRightLeft className="h-4 w-4" />
              {t('inspectorMoveReasign')}
            </Button>

            <Button
              variant="outline"
              className="justify-start gap-2"
              onClick={() => onReservationStatus(selectedReservation, 'confirmed')}
              disabled={actionLoading || selectedReservation.status === 'confirmed'}
            >
              <Clock3 className="h-4 w-4" />
              {t('inspectorMarkSeated')}
            </Button>

            <Button
              variant="outline"
              className="justify-start gap-2"
              onClick={() => onReservationStatus(selectedReservation, 'completed')}
              disabled={actionLoading || selectedReservation.status === 'completed'}
            >
              <CheckCheck className="h-4 w-4" />
              {t('inspectorMarkCompleted')}
            </Button>

            <Button
              variant="outline"
              className="justify-start gap-2 text-rose-700"
              onClick={() => onReservationStatus(selectedReservation, 'cancelled')}
              disabled={actionLoading || selectedReservation.status === 'cancelled'}
            >
              <CircleOff className="h-4 w-4" />
              {t('inspectorCancelReservation')}
            </Button>
          </div>
        </div>
      )}

      {mode === 'table' && selectedTable && (
        <div className="mt-4 space-y-3">
          <div>
            <p className="text-sm font-semibold">{selectedTable.name}</p>
            <p className="text-xs text-muted-foreground">
              {selectedTable.min_capacity === selectedTable.max_capacity
                ? t('inspectorCapacityExact', { count: selectedTable.min_capacity })
                : t('inspectorCapacityRange', { min: selectedTable.min_capacity, max: selectedTable.max_capacity })}
            </p>
            <p className="text-xs text-muted-foreground">
              {t('inspectorSection', { zone: zoneLbl(selectedTable.zone) })}
            </p>
          </div>

          <div className="rounded-lg border p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('inspectorCurrentState')}
            </p>
            <span
              className={`mt-2 inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${tableStateClass(selectedTable.current_state)}`}
            >
              {tableLbl(selectedTable.current_state)}
            </span>
            <p className="mt-2 text-xs text-muted-foreground">
              {selectedTable.next_reservation_time
                ? t('inspectorNextReservation', { time: selectedTable.next_reservation_time })
                : t('inspectorNoNextReservation')}
            </p>
            <p className="text-xs text-muted-foreground">
              {t('inspectorServerAssigned', { name: selectedStaffLabel ?? t('inspectorNoServer') })}
            </p>
            <p className="text-xs text-muted-foreground">
              {t('inspectorCoverageApplied', { service: svcLbl(selectedTable.assignment_service) })}
            </p>
          </div>

          {selectedTable.assignment_service === 'all' && assignmentService !== 'all' && (
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
              {t('inspectorInheritance', { service: svcLbl(assignmentService) })}
            </div>
          )}

          {!selectedTable.assigned_server_id && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
              {t('inspectorNoServerWarning')}
            </div>
          )}

          <div className="rounded-lg border p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('inspectorServerTitle')}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {t('inspectorAssignDate', { date: assignmentDate, service: svcLbl(assignmentService) })}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {assignmentService === 'all'
                ? t('inspectorAssignHelpAll')
                : t('inspectorAssignHelpService', { service: svcLbl(assignmentService) })}
            </p>
            <div className="mt-2 space-y-2">
              <select
                value={selectedStaffId}
                onChange={(event) => setSelectedStaffId(event.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                disabled={assignmentUpdating || assignableServers.length === 0}
              >
                <option value="">{t('inspectorUnassigned')}</option>
                {assignableServers.map((staff) => (
                  <option key={staff.id} value={staff.id}>
                    {staff.full_name} ({staff.role})
                  </option>
                ))}
              </select>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={assignmentUpdating || !selectedStaffId || !selectedStaffDirty}
                  onClick={() => onAssignServer(selectedTable, selectedStaffId)}
                >
                  {t('inspectorSaveAssignment')}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={assignmentUpdating || !selectedTable.assigned_server_id}
                  onClick={() => onClearServer(selectedTable)}
                >
                  {t('inspectorClearAssignment')}
                </Button>
              </div>
            </div>
          </div>

          {assignableServers.length === 0 && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
              {t('inspectorNoStaff')}
            </div>
          )}

          <div className="rounded-lg border border-dashed p-3 text-xs text-muted-foreground">
            <Users className="mb-1 h-4 w-4" />
            {t('inspectorManualNote')}
          </div>
        </div>
      )}
    </aside>
  )
}
