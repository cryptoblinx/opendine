'use client'

import { useTranslations } from 'next-intl'
import type {
  HostBoardReservationSummary,
  HostBoardSessionSummary,
  HostBoardSlot,
  HostBoardTableSummary,
} from './types'
import { SectionTableList } from './SectionTableList'

interface FloorScheduleGridProps {
  sections: string[]
  slots: HostBoardSlot[]
  slotIntervalMinutes: number
  selectedSlotTime?: string | null
  tables: HostBoardTableSummary[]
  reservations: HostBoardReservationSummary[]
  sessions: HostBoardSessionSummary[]
  selectedReservationId?: string | null
  selectedTableId?: string | null
  onSelectTable: (table: HostBoardTableSummary) => void
  onSelectReservation: (reservation: HostBoardReservationSummary) => void
  onSelectSlot: (slot: HostBoardSlot) => void
  autoAssignAvailable?: boolean
}

export function FloorScheduleGrid({
  sections,
  slots,
  slotIntervalMinutes,
  selectedSlotTime,
  tables,
  reservations,
  sessions,
  selectedReservationId,
  selectedTableId,
  onSelectTable,
  onSelectReservation,
  onSelectSlot,
  autoAssignAvailable = false,
}: FloorScheduleGridProps) {
  const t = useTranslations('hostBoard')

  const zoneLbl = (zone?: string | null) =>
    ({ indoor: t('zoneIndoor'), outdoor: t('zoneOutdoor'), terrace: t('zoneTerrace'), bar: t('zoneBar'), private: t('zonePrivate'), other: t('zoneOther'), __none__: t('zoneNone') } as Record<string, string>)[zone ?? '__none__'] ?? (zone ?? t('zoneNone'))

  const reservationsByTable = reservations.reduce<Record<string, HostBoardReservationSummary[]>>(
    (acc, reservation) => {
      if (!reservation.table_id) return acc
      ;(acc[reservation.table_id] ??= []).push(reservation)
      return acc
    },
    {}
  )
  const sessionsByTable = sessions.reduce<Record<string, HostBoardSessionSummary[]>>((acc, session) => {
    ;(acc[session.table_id] ??= []).push(session)
    return acc
  }, {})

  const unassignedReservations = reservations.filter((reservation) => !reservation.table_id)

  return (
    <div className="space-y-4 rounded-xl border bg-card p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">{t('floorTitle')}</h2>
        <p className="text-xs text-muted-foreground">
          {t('floorHint', { interval: slotIntervalMinutes })}
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5 text-[11px]">
        <span className="rounded-full bg-blue-100 px-2 py-0.5 font-medium text-blue-800">
          {t('floorLegendReservation')}
        </span>
        <span className="rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-800">
          {t('floorLegendActiveSession')}
        </span>
        <span className="rounded-full bg-rose-100 px-2 py-0.5 font-medium text-rose-800">
          {t('floorLegendBlocked')}
        </span>
        <span className="rounded-full bg-primary/10 px-2 py-0.5 font-medium text-primary">
          {t('floorLegendSelectedSlot')}
        </span>
      </div>

      {unassignedReservations.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber-800">
            {t('floorUnassignedHeader', { count: unassignedReservations.length })}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {unassignedReservations.map((reservation) => (
              <button
                key={reservation.id}
                type="button"
                onClick={() => onSelectReservation(reservation)}
                className="rounded-md border border-amber-200 bg-white px-2 py-1 text-xs text-start text-amber-900 hover:bg-amber-100"
              >
                {reservation.reservation_start} - {reservation.guest_name ?? t('reservationGuest')} -{' '}
                {reservation.party_size}p
              </button>
            ))}
          </div>
        </div>
      )}

      {sections.length === 0 ? (
        <div className="rounded-lg border border-dashed p-6 text-sm text-muted-foreground">
          {t('floorNoActiveZones')}
        </div>
      ) : (
        <div className="space-y-5">
          {sections.map((section) => {
            const sectionTables = tables.filter((table) =>
              section === '__none__' ? !table.zone : table.zone === section
            )
            if (sectionTables.length === 0) return null
            return (
              <SectionTableList
                key={section}
                section={section}
                slots={slots}
                slotIntervalMinutes={slotIntervalMinutes}
                selectedSlotTime={selectedSlotTime}
                tables={sectionTables}
                reservationsByTable={reservationsByTable}
                sessionsByTable={sessionsByTable}
                selectedReservationId={selectedReservationId}
                selectedTableId={selectedTableId}
                onSelectTable={onSelectTable}
                onSelectReservation={onSelectReservation}
                onSelectSlot={onSelectSlot}
                autoAssignAvailable={autoAssignAvailable}
              />
            )
          })}
        </div>
      )}

      {sections.length > 0 && (
        <p className="text-xs text-muted-foreground">
          {t('floorActiveZones', { list: sections.map((section) => zoneLbl(section)).join(', ') })}
        </p>
      )}
    </div>
  )
}
