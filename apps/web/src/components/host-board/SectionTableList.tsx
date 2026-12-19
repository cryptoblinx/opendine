'use client'

import { useTranslations } from 'next-intl'
import type {
  HostBoardReservationSummary,
  HostBoardSessionSummary,
  HostBoardSlot,
  HostBoardTableSummary,
} from './types'
import { ReservationBlock } from './ReservationBlock'
import { assignmentSourceLabelKey } from './autoAssign'
import { tableStateClass, toMinutes } from './utils'

const SLOT_WIDTH_PX = 72

interface SectionTableListProps {
  section: string
  slots: HostBoardSlot[]
  slotIntervalMinutes: number
  selectedSlotTime?: string | null
  tables: HostBoardTableSummary[]
  reservationsByTable: Record<string, HostBoardReservationSummary[]>
  sessionsByTable: Record<string, HostBoardSessionSummary[]>
  selectedReservationId?: string | null
  selectedTableId?: string | null
  onSelectTable: (table: HostBoardTableSummary) => void
  onSelectReservation: (reservation: HostBoardReservationSummary) => void
  onSelectSlot: (slot: HostBoardSlot) => void
  autoAssignAvailable?: boolean
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value))
}

export function SectionTableList({
  section,
  slots,
  slotIntervalMinutes,
  selectedSlotTime,
  tables,
  reservationsByTable,
  sessionsByTable,
  selectedReservationId,
  selectedTableId,
  onSelectTable,
  onSelectReservation,
  onSelectSlot,
  autoAssignAvailable = false,
}: SectionTableListProps) {
  const t = useTranslations('hostBoard')

  const zoneLbl = (zone?: string | null) =>
    ({ indoor: t('zoneIndoor'), outdoor: t('zoneOutdoor'), terrace: t('zoneTerrace'), bar: t('zoneBar'), private: t('zonePrivate'), other: t('zoneOther'), __none__: t('zoneNone') } as Record<string, string>)[zone ?? '__none__'] ?? (zone ?? t('zoneNone'))

  const tableLbl = (state: string) =>
    ({ free: t('tableStateFree'), reserved: t('tableStateReserved'), session_open: t('tableStateSessionOpen'), session_blocked: t('tableStateSessionBlocked'), inactive: t('tableStateInactive') } as Record<string, string>)[state] ?? state

  const svcLbl = (svc?: string | null) =>
    ({ all: t('serviceAll'), lunch: t('serviceLunch'), dinner: t('serviceDinner') } as Record<string, string>)[svc ?? ''] ?? t('serviceNone')

  if (tables.length === 0 || slots.length === 0) return null

  const firstSlot = toMinutes(slots[0].time)
  const timelineMinutes = slots.length * slotIntervalMinutes
  const timelineWidth = slots.length * SLOT_WIDTH_PX
  const pxPerMinute = timelineWidth / timelineMinutes

  function getBlockMetrics(start: string, end: string | null | undefined) {
    const startMins = toMinutes(start)
    const endMins = end ? toMinutes(end) : firstSlot + timelineMinutes
    const rawLeft = (startMins - firstSlot) * pxPerMinute
    const rawWidth = Math.max(SLOT_WIDTH_PX * 0.85, (endMins - startMins) * pxPerMinute)
    // Offset from the inline start. The slot grid is direction-aware, so this
    // stays aligned with the first column in both LTR and RTL. The floor plan
    // elsewhere keeps physical `left` because those coordinates are a canvas.
    const left = clamp(rawLeft, 0, timelineWidth - 8)
    const width = clamp(rawWidth, 20, timelineWidth - left)
    return { left, width }
  }

  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold">{zoneLbl(section)}</h3>
        <span className="text-xs text-muted-foreground">
          {t('sectionTableCount', { count: tables.length })}
        </span>
      </div>

      <div className="overflow-x-auto rounded-lg border">
        <div className="min-w-[780px]">
          <div className="grid border-b bg-muted/20 lg:grid-cols-[240px_1fr]">
            <div className="sticky start-0 z-20 border-e bg-muted/30 p-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t('sectionTableHeader')}
            </div>
            <div className="relative" style={{ width: timelineWidth }}>
              <div
                className="grid"
                style={{ gridTemplateColumns: `repeat(${slots.length}, ${SLOT_WIDTH_PX}px)` }}
              >
                {slots.map((slot) => {
                  const minute = Number(slot.time.split(':')[1] || '0')
                  const isHour = minute === 0
                  const isSelected = selectedSlotTime === slot.time
                  return (
                    <button
                      key={`${section}-header-${slot.time}`}
                      type="button"
                      onClick={() => onSelectSlot(slot)}
                      className={`h-8 border-e px-1 text-center text-[10px] font-medium ${
                        isSelected ? 'bg-primary/15 text-primary' : 'text-muted-foreground'
                      }`}
                    >
                      <span className={isHour ? 'font-bold text-foreground' : ''}>{slot.time}</span>
                    </button>
                  )
                })}
              </div>
            </div>
          </div>

          {tables.map((table) => {
            const reservationBlocks = reservationsByTable[table.id] ?? []
            const sessionBlocks = sessionsByTable[table.id] ?? []
            const selectedTable = table.id === selectedTableId
            return (
              <div
                key={table.id}
                className={`grid border-b last:border-b-0 lg:grid-cols-[240px_1fr] ${
                  selectedTable ? 'bg-primary/5' : ''
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelectTable(table)}
                  className="sticky start-0 z-10 space-y-1 border-e bg-card p-3 text-start hover:bg-muted/40"
                >
                  <div className="flex items-center justify-between">
                    <p className="font-semibold">{table.name}</p>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${tableStateClass(table.current_state)}`}
                    >
                      {tableLbl(table.current_state)}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {table.min_capacity === table.max_capacity
                      ? t('sectionTableCapacityExact', { count: table.min_capacity })
                      : t('sectionTableCapacityRange', { min: table.min_capacity, max: table.max_capacity })}
                  </p>
                  <p className="text-[11px] text-muted-foreground">
                    {table.next_reservation_time
                      ? t('sectionNextReservation', { time: table.next_reservation_time })
                      : t('sectionNoNextReservation')}
                  </p>
                  <p
                    className={`text-[11px] ${
                      table.assigned_server ? 'text-foreground' : 'text-amber-700'
                    }`}
                  >
                    {t('sectionServer')}{' '}
                    <span className={table.assigned_server ? 'font-medium' : 'font-semibold'}>
                      {table.assigned_server ?? t('sectionUnassigned')}
                    </span>
                  </p>
                  {table.assigned_server && (
                    <p className="text-[10px] text-muted-foreground">
                      {t('sectionCoverage', { service: svcLbl(table.assignment_service) })}
                      {assignmentSourceLabelKey(table.assignment_source, autoAssignAvailable) && (
                        <span className="ml-1 rounded bg-muted px-1 py-px font-medium">
                          {t(assignmentSourceLabelKey(table.assignment_source, autoAssignAvailable)!)}
                        </span>
                      )}
                    </p>
                  )}
                </button>

                <div className="relative h-14" style={{ width: timelineWidth }}>
                  <div
                    className="absolute inset-0 grid"
                    style={{ gridTemplateColumns: `repeat(${slots.length}, ${SLOT_WIDTH_PX}px)` }}
                  >
                    {slots.map((slot) => {
                      const isSelected = selectedSlotTime === slot.time
                      return (
                        <button
                          key={`${table.id}-${slot.time}`}
                          type="button"
                          onClick={() => onSelectSlot(slot)}
                          className={`border-e last:border-e-0 ${
                            slot.state === 'closed' ? 'bg-stone-100/80' : 'bg-white'
                          } ${isSelected ? 'bg-primary/10' : 'hover:bg-primary/5'}`}
                        />
                      )
                    })}
                  </div>

                  {sessionBlocks.map((session) => {
                    const metrics = getBlockMetrics(session.session_start, session.session_end)
                    return (
                      <div
                        key={session.id}
                        className={`absolute top-2 h-10 rounded-md border px-2 text-[11px] font-medium ${
                          session.status === 'blocked'
                            ? 'border-rose-200 bg-rose-100 text-rose-800'
                            : 'border-amber-200 bg-amber-100 text-amber-800'
                        }`}
                        style={{ insetInlineStart: metrics.left, width: metrics.width }}
                        title={`${session.status}`}
                      >
                        {session.status === 'blocked' ? t('sectionSessionBlocked') : t('sectionSessionActive')}
                      </div>
                    )
                  })}

                  {reservationBlocks.map((reservation) => {
                    const metrics = getBlockMetrics(
                      reservation.reservation_start,
                      reservation.reservation_end
                    )
                    return (
                      <ReservationBlock
                        key={reservation.id}
                        reservation={reservation}
                        left={metrics.left}
                        width={metrics.width}
                        selected={reservation.id === selectedReservationId}
                        onClick={onSelectReservation}
                      />
                    )
                  })}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}
