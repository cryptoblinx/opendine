'use client'

import { useTranslations } from 'next-intl'
import type { HostBoardReservationSummary } from './types'
import { ZONE_LABEL_KEY, type DinerZone } from '@/lib/dinerZones'
import { reservationStatusClass } from './utils'

interface ReservationBlockProps {
  reservation: HostBoardReservationSummary
  left: number
  width: number
  selected: boolean
  onClick: (reservation: HostBoardReservationSummary) => void
}

export function ReservationBlock({
  reservation,
  left,
  width,
  selected,
  onClick,
}: ReservationBlockProps) {
  const t = useTranslations('hostBoard')
  const guestName = reservation.guest_name ?? t('reservationGuest')
  const asked = reservation.requested_zone as DinerZone | null | undefined
  const zoneNote =
    asked && asked in ZONE_LABEL_KEY ? ` · ${t('requestedZone', { zone: t(ZONE_LABEL_KEY[asked]) })}` : ''

  return (
    <button
      type="button"
      onClick={() => onClick(reservation)}
      className={`absolute top-2 h-10 rounded-md border px-2 text-start text-[11px] font-medium shadow-sm transition ${
        reservationStatusClass(reservation.status)
      } ${selected ? 'ring-2 ring-primary ring-offset-1' : 'hover:opacity-90'}`}
      style={{ insetInlineStart: left, width }}
      title={`${guestName} · ${reservation.party_size}p${zoneNote}`}
    >
      <span className="block truncate">
        {guestName} · {reservation.party_size}p{zoneNote}
      </span>
    </button>
  )
}
