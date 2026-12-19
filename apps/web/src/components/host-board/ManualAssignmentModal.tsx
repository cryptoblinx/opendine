'use client'

import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'

import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import type {
  HostBoardInspectionResponse,
  HostBoardMovePayload,
  HostBoardReservationSummary,
  HostBoardTableSummary,
} from './types'

interface ManualAssignmentModalProps {
  open: boolean
  restaurantId?: string
  reservation: HostBoardReservationSummary | null
  defaultDate: string
  zoneFilter?: string
  tables: HostBoardTableSummary[]
  submitPending?: boolean
  submitError?: string | null
  onOpenChange: (open: boolean) => void
  onSubmit: (payload: HostBoardMovePayload) => Promise<void>
}

function todayIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function ManualAssignmentModal({
  open,
  restaurantId,
  reservation,
  defaultDate,
  zoneFilter,
  tables,
  submitPending,
  submitError,
  onOpenChange,
  onSubmit,
}: ManualAssignmentModalProps) {
  const t = useTranslations('hostBoard')

  const zoneLbl = (zone?: string | null) =>
    ({ indoor: t('zoneIndoor'), outdoor: t('zoneOutdoor'), terrace: t('zoneTerrace'), bar: t('zoneBar'), private: t('zonePrivate'), other: t('zoneOther'), __none__: t('zoneNone') } as Record<string, string>)[zone ?? '__none__'] ?? (zone ?? t('zoneNone'))

  const [reservationDate, setReservationDate] = useState(defaultDate || todayIso())
  const [reservationStart, setReservationStart] = useState('20:00')
  const [partySize, setPartySize] = useState('2')
  const [tableId, setTableId] = useState('')

  useEffect(() => {
    if (!reservation) return
    setReservationDate(defaultDate || todayIso())
    setReservationStart(reservation.reservation_start.slice(0, 5))
    setPartySize(String(reservation.party_size))
    setTableId(reservation.table_id ?? '')
  }, [defaultDate, reservation])

  const inspectionQuery = useQuery<HostBoardInspectionResponse>({
    queryKey: [
      'host-board-inspect-modal',
      restaurantId,
      reservationDate,
      reservationStart,
      partySize,
      zoneFilter,
      reservation?.id,
      open,
    ],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/host-board/inspect`, {
          params: {
            date: reservationDate,
            time: reservationStart,
            party_size: Number(partySize),
            zone: zoneFilter || undefined,
            exclude_reservation_id: reservation?.id,
          },
        })
        .then((res) => res.data),
    enabled:
      open &&
      !!restaurantId &&
      !!reservation &&
      !!reservationDate &&
      !!reservationStart &&
      !!partySize,
    staleTime: 10_000,
  })

  const filteredTables = useMemo(() => {
    return tables
      .filter((table) => table.is_active)
      .filter((table) => {
        const size = Number(partySize)
        if (Number.isNaN(size)) return true
        return size >= table.min_capacity && size <= table.max_capacity
      })
      .filter((table) => {
        if (!zoneFilter) return true
        if (zoneFilter === '__none__') return !table.zone
        return table.zone === zoneFilter
      })
  }, [tables, partySize, zoneFilter])

  const selectedTableIsRecommended =
    !tableId ||
    !!inspectionQuery.data?.recommended_tables.some((recommended) => recommended.id === tableId)

  async function handleSubmit() {
    if (!reservationDate || !reservationStart || !partySize) return
    await onSubmit({
      reservation_date: reservationDate,
      reservation_start: reservationStart,
      party_size: Number(partySize),
      table_id: tableId || undefined,
    })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{t('modalTitle')}</DialogTitle>
        </DialogHeader>

        {!reservation ? (
          <p className="text-sm text-muted-foreground">{t('modalSelectFirst')}</p>
        ) : (
          <div className="space-y-4">
            <div className="rounded-lg border bg-muted/30 p-3 text-sm">
              <p className="font-medium">
                {reservation.guest_name ?? t('inspectorGuest')} - {reservation.party_size}p
              </p>
              <p className="text-xs text-muted-foreground">
                {t('modalCurrentSlot', { start: reservation.reservation_start, end: reservation.reservation_end })}
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="space-y-1">
                <span className="text-xs font-medium text-muted-foreground">{t('modalDate')}</span>
                <Input
                  type="date"
                  value={reservationDate}
                  onChange={(event) => setReservationDate(event.target.value)}
                />
              </label>
              <label className="space-y-1">
                <span className="text-xs font-medium text-muted-foreground">{t('modalTime')}</span>
                <Input
                  type="time"
                  value={reservationStart}
                  onChange={(event) => setReservationStart(event.target.value)}
                />
              </label>
              <label className="space-y-1">
                <span className="text-xs font-medium text-muted-foreground">{t('modalPersons')}</span>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={partySize}
                  onChange={(event) => setPartySize(event.target.value)}
                />
              </label>
              <label className="space-y-1">
                <span className="text-xs font-medium text-muted-foreground">{t('modalTable')}</span>
                <select
                  value={tableId}
                  onChange={(event) => setTableId(event.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <option value="">{t('modalAutoAssign')}</option>
                  {filteredTables.map((table) => (
                    <option key={table.id} value={table.id}>
                      {table.name} - {table.min_capacity}-{table.max_capacity}p - {zoneLbl(table.zone)}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="rounded-lg border p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                {t('modalSlotAvailability')}
              </p>
              {inspectionQuery.isLoading ? (
                <p className="mt-2 text-sm text-muted-foreground">{t('modalCalculating')}</p>
              ) : inspectionQuery.data ? (
                <div className="mt-2 space-y-2">
                  <p className="text-sm">
                    {t('modalSlotStatus', { state: inspectionQuery.data.slot_state })}
                  </p>
                  {inspectionQuery.data.reason && (
                    <p className="text-xs text-muted-foreground">{inspectionQuery.data.reason}</p>
                  )}
                  {inspectionQuery.data.recommended_tables.length > 0 && (
                    <div className="text-xs text-muted-foreground">
                      {t('modalRecommended', {
                        tables: inspectionQuery.data.recommended_tables
                          .map((table) => `${table.name} (${table.min_capacity}-${table.max_capacity}p)`)
                          .join(', '),
                      })}
                    </div>
                  )}
                  {inspectionQuery.data.alternative_times.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {inspectionQuery.data.alternative_times.map((item) => (
                        <span
                          key={item}
                          className="rounded-full bg-muted px-2 py-0.5 text-[11px] font-medium"
                        >
                          {item}
                        </span>
                      ))}
                    </div>
                  )}
                  {!selectedTableIsRecommended && (
                    <p className="rounded-md border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900">
                      {t('modalNotRecommended')}
                    </p>
                  )}
                </div>
              ) : (
                <p className="mt-2 text-sm text-muted-foreground">
                  {t('modalCompleteInspect')}
                </p>
              )}
            </div>

            <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
              {t('modalBackendNote')}
            </div>

            {submitError && (
              <div className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
                {submitError}
              </div>
            )}
          </div>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t('modalCancel')}
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={!reservation || !!submitPending || inspectionQuery.isLoading}
          >
            {submitPending ? t('modalSaving') : t('modalSaveMove')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
