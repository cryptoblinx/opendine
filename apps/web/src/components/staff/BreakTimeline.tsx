'use client'

import { useTranslations } from 'next-intl'

interface ClockEvent {
  event_type: 'clock_in' | 'clock_out' | 'break_start' | 'break_end'
  occurred_at: string
}

interface BreakTimelineProps {
  shiftStart: string
  shiftEnd: string | null
  clockEvents: ClockEvent[]
  breakMinutes: number
}

export function BreakTimeline({ shiftStart, shiftEnd, clockEvents, breakMinutes }: BreakTimelineProps) {
  const t = useTranslations('compliance.breaks')

  if (!shiftEnd) return null

  const start = new Date(shiftStart).getTime()
  const end = new Date(shiftEnd).getTime()
  const totalMs = end - start
  if (totalMs <= 0) return null

  type Segment = { type: 'work' | 'break'; startMs: number; durationMs: number }
  const segments: Segment[] = []

  let cursor = start
  const breakEvents = clockEvents
    .filter(e => e.event_type === 'break_start' || e.event_type === 'break_end')
    .sort((a, b) => new Date(a.occurred_at).getTime() - new Date(b.occurred_at).getTime())

  for (let i = 0; i < breakEvents.length; i++) {
    const ev = breakEvents[i]
    const evTs = new Date(ev.occurred_at).getTime()
    if (ev.event_type === 'break_start') {
      if (evTs > cursor) segments.push({ type: 'work', startMs: cursor, durationMs: evTs - cursor })
      const nextEnd = breakEvents[i + 1]
      const breakEndTs = nextEnd?.event_type === 'break_end'
        ? new Date(nextEnd.occurred_at).getTime()
        : evTs + 15 * 60 * 1000
      segments.push({ type: 'break', startMs: evTs, durationMs: breakEndTs - evTs })
      cursor = breakEndTs
      if (nextEnd?.event_type === 'break_end') i++
    }
  }
  if (cursor < end) segments.push({ type: 'work', startMs: cursor, durationMs: end - cursor })

  return (
    <div className="mt-4">
      <p className="text-xs font-medium text-stone-400 uppercase tracking-wide mb-2">{t('title')}</p>
      <div className="flex rounded-lg overflow-hidden h-6">
        {segments.map((seg, i) => {
          const pct = (seg.durationMs / totalMs) * 100
          const mins = Math.round(seg.durationMs / 60000)
          return (
            <div
              key={i}
              style={{ width: `${pct}%` }}
              title={`${seg.type === 'work' ? t('working') : t('break')}: ${mins} ${t('minutes')}`}
              className={`relative ${seg.type === 'work' ? 'bg-emerald-400' : 'bg-amber-400'}`}
            >
              {pct > 8 && (
                <span className="absolute inset-0 flex items-center justify-center text-white text-xs font-medium">
                  {mins}m
                </span>
              )}
            </div>
          )
        })}
      </div>
      <p className="text-xs text-stone-400 mt-1">{t('total')}: {breakMinutes} {t('minutes')}</p>
    </div>
  )
}
