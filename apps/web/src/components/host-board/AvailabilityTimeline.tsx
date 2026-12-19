'use client'

import { useTranslations } from 'next-intl'
import type { HostBoardSlot } from './types'
import { slotStateClass } from './utils'

interface AvailabilityTimelineProps {
  slots: HostBoardSlot[]
  selectedTime?: string | null
  onSelectSlot: (slot: HostBoardSlot) => void
}

export function AvailabilityTimeline({
  slots,
  selectedTime,
  onSelectSlot,
}: AvailabilityTimelineProps) {
  const t = useTranslations('hostBoard')

  const slotLbl = (state: string) =>
    ({ available: t('slotStateAvailable'), limited: t('slotStateLimited'), full: t('slotStateFull'), closed: t('slotStateClosed') } as Record<string, string>)[state] ?? state

  if (slots.length === 0) {
    return (
      <div className="rounded-xl border bg-card p-4 text-sm text-muted-foreground">
        {t('timelineNoSlots')}
      </div>
    )
  }

  const counts = slots.reduce(
    (acc, slot) => {
      acc[slot.state] += 1
      return acc
    },
    { available: 0, limited: 0, full: 0, closed: 0 }
  )
  const selectedSlot = selectedTime ? slots.find((slot) => slot.time === selectedTime) : null

  return (
    <div className="rounded-xl border bg-card p-3">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">{t('timelineTitle')}</p>
        <p className="text-xs text-muted-foreground">{t('timelineHint')}</p>
      </div>
      <div className="mb-3 flex flex-wrap gap-2 text-[11px]">
        <span className="rounded-full bg-emerald-100 px-2 py-1 font-semibold text-emerald-800">
          {t('timelineAvailable', { count: counts.available })}
        </span>
        <span className="rounded-full bg-amber-100 px-2 py-1 font-semibold text-amber-800">
          {t('timelineLimited', { count: counts.limited })}
        </span>
        <span className="rounded-full bg-rose-100 px-2 py-1 font-semibold text-rose-800">
          {t('timelineFull', { count: counts.full })}
        </span>
        <span className="rounded-full bg-stone-200 px-2 py-1 font-semibold text-stone-700">
          {t('timelineClosed', { count: counts.closed })}
        </span>
      </div>

      <div className="overflow-x-auto pb-1">
        <div className="flex min-w-max gap-2">
          {slots.map((slot) => {
            const selected = slot.time === selectedTime
            return (
              <button
                key={slot.time}
                type="button"
                onClick={() => onSelectSlot(slot)}
                className={`w-28 rounded-lg border p-2 text-start transition ${slotStateClass(slot.state)} ${
                  selected ? 'ring-2 ring-primary ring-offset-1' : 'hover:opacity-90'
                }`}
              >
                <p className="font-mono text-base font-bold leading-none">{slot.time}</p>
                <p className="mt-1 text-[11px] uppercase tracking-wide">{slotLbl(slot.state)}</p>
                <p className="mt-1 text-[11px] font-medium">
                  {t('timelineTablesFree', { available: slot.available_tables, total: slot.total_tables })}
                </p>
                {slot.state !== 'available' && (
                  <p className="mt-1 line-clamp-2 text-[10px]">
                    {slot.reason ??
                      t('timelineBlocks', { reservations: slot.blocked_by_reservations, sessions: slot.blocked_by_sessions })}
                  </p>
                )}
              </button>
            )
          })}
        </div>
      </div>

      {selectedSlot && (
        <div className="mt-3 rounded-lg border bg-muted/30 p-2 text-xs text-muted-foreground">
          <span className="font-semibold text-foreground">{selectedSlot.time}</span>
          {' — '}{slotLbl(selectedSlot.state)}
          {' — '}{t('timelineTablesFree', { available: selectedSlot.available_tables, total: selectedSlot.total_tables })}
          {' — '}{t('timelineBlocks', { reservations: selectedSlot.blocked_by_reservations, sessions: selectedSlot.blocked_by_sessions })}
          {selectedSlot.reason ? ` — ${selectedSlot.reason}` : ''}
        </div>
      )}
    </div>
  )
}
