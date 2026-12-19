'use client'

import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, getErrorMessage } from '@/lib/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { toast } from '@/hooks/use-toast'
import { useTranslations } from 'next-intl'
import type { RestaurantHours } from '@opendine/types'

// ─── Types ────────────────────────────────────────────────────────────────────

interface Period {
  opens_at: string
  closes_at: string
}

interface DayState {
  is_closed: boolean
  periods: Period[]
}

type HoursState = Record<number, DayState> // 0=Monday … 6=Sunday

// ─── Constants ────────────────────────────────────────────────────────────────

const DEFAULT_PERIODS: Period[] = [
  { opens_at: '13:00', closes_at: '16:00' },
  { opens_at: '20:30', closes_at: '23:30' },
]

// ─── Helpers ──────────────────────────────────────────────────────────────────

function buildInitialState(hours: RestaurantHours[]): HoursState {
  const state: HoursState = {}

  // Pre-fill all 7 days with sane defaults
  for (let d = 0; d < 7; d++) {
    state[d] = { is_closed: d === 6, periods: [...DEFAULT_PERIODS.map(p => ({ ...p }))] }
  }

  if (!hours.length) return state

  // Group incoming hours by day_of_week
  const byDay: Record<number, RestaurantHours[]> = {}
  for (const h of hours) {
    if (!byDay[h.day_of_week]) byDay[h.day_of_week] = []
    byDay[h.day_of_week].push(h)
  }

  for (let d = 0; d < 7; d++) {
    const entries = byDay[d]
    if (!entries?.length) continue

    const isClosed = entries.some(e => e.is_closed)
    const periods = entries
      .filter(e => !e.is_closed && e.opens_at && e.closes_at)
      .map(e => ({ opens_at: e.opens_at!, closes_at: e.closes_at! }))

    state[d] = {
      is_closed: isClosed,
      periods: periods.length ? periods : [...DEFAULT_PERIODS.map(p => ({ ...p }))],
    }
  }

  return state
}

function stateToPayload(state: HoursState) {
  const payload: { day_of_week: number; opens_at?: string; closes_at?: string; is_closed: boolean }[] = []

  for (let d = 0; d < 7; d++) {
    const day = state[d]
    if (day.is_closed) {
      payload.push({ day_of_week: d, is_closed: true })
    } else {
      for (const period of day.periods) {
        payload.push({
          day_of_week: d,
          is_closed: false,
          opens_at: period.opens_at,
          closes_at: period.closes_at,
        })
      }
    }
  }

  return payload
}

// ─── Component ────────────────────────────────────────────────────────────────

interface Props {
  restaurantId: string
  hours: RestaurantHours[]
}

export function HoursEditor({ restaurantId, hours }: Props) {
  const qc = useQueryClient()
  const t = useTranslations('hours')
  const DAY_NAMES = [t('day0'), t('day1'), t('day2'), t('day3'), t('day4'), t('day5'), t('day6')]
  const [state, setState] = useState<HoursState>(() => buildInitialState(hours))

  const { mutate: saveHours, isPending } = useMutation({
    mutationFn: (payload: ReturnType<typeof stateToPayload>) =>
      api.put(`/restaurants/${restaurantId}/hours`, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
      toast({ title: t('saved') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  function toggleClosed(day: number) {
    setState(prev => ({
      ...prev,
      [day]: { ...prev[day], is_closed: !prev[day].is_closed },
    }))
  }

  function updatePeriod(day: number, idx: number, field: 'opens_at' | 'closes_at', value: string) {
    setState(prev => {
      const periods = prev[day].periods.map((p, i) => (i === idx ? { ...p, [field]: value } : p))
      return { ...prev, [day]: { ...prev[day], periods } }
    })
  }

  function addPeriod(day: number) {
    setState(prev => ({
      ...prev,
      [day]: {
        ...prev[day],
        periods: [...prev[day].periods, { opens_at: '20:30', closes_at: '23:30' }],
      },
    }))
  }

  function removePeriod(day: number, idx: number) {
    setState(prev => {
      const periods = prev[day].periods.filter((_, i) => i !== idx)
      return { ...prev, [day]: { ...prev[day], periods: periods.length ? periods : [{ opens_at: '13:00', closes_at: '16:00' }] } }
    })
  }

  function handleSave() {
    saveHours(stateToPayload(state))
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('title')}</CardTitle>
        <CardDescription>{t('description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {DAY_NAMES.map((name, day) => {
          const dayState = state[day]
          return (
            <div
              key={day}
              className={`rounded-lg border p-3 transition-colors ${dayState.is_closed ? 'bg-stone-50 border-stone-100' : 'bg-white border-stone-200'}`}
            >
              <div className="flex items-center justify-between gap-4">
                {/* Day name */}
                <span className={`w-24 text-sm font-medium flex-shrink-0 ${dayState.is_closed ? 'text-stone-400' : 'text-stone-900'}`}>
                  {name}
                </span>

                {/* Periods */}
                {!dayState.is_closed && (
                  <div className="flex-1 space-y-2">
                    {dayState.periods.map((period, idx) => (
                      <div key={idx} className="flex items-center gap-2">
                        <input
                          type="time"
                          value={period.opens_at}
                          onChange={e => updatePeriod(day, idx, 'opens_at', e.target.value)}
                          className="w-28 px-2 py-1 text-sm border border-stone-200 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-400"
                        />
                        <span className="text-stone-400 text-xs">–</span>
                        <input
                          type="time"
                          value={period.closes_at}
                          onChange={e => updatePeriod(day, idx, 'closes_at', e.target.value)}
                          className="w-28 px-2 py-1 text-sm border border-stone-200 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-400"
                        />
                        {dayState.periods.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removePeriod(day, idx)}
                            className="text-stone-300 hover:text-red-400 text-base leading-none"
                            title={t('deleteShift')}
                          >
                            ×
                          </button>
                        )}
                      </div>
                    ))}
                    {dayState.periods.length < 3 && (
                      <button
                        type="button"
                        onClick={() => addPeriod(day)}
                        className="text-xs text-orange-600 hover:text-orange-700 font-medium"
                      >
                        {t('addShift')}
                      </button>
                    )}
                  </div>
                )}

                {dayState.is_closed && (
                  <span className="flex-1 text-xs text-stone-400 italic">{t('closed')}</span>
                )}

                {/* Toggle */}
                <button
                  type="button"
                  onClick={() => toggleClosed(day)}
                  className={`relative flex-shrink-0 w-10 h-5 rounded-full transition-colors focus:outline-none ${
                    dayState.is_closed ? 'bg-stone-200' : 'bg-orange-500'
                  }`}
                  title={dayState.is_closed ? t('markOpen') : t('markClosed')}
                >
                  <span
                    className={`absolute top-0.5 start-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${
                      dayState.is_closed ? 'translate-x-0' : 'translate-x-5'
                    }`}
                  />
                </button>
              </div>
            </div>
          )
        })}

        <Button
          type="button"
          onClick={handleSave}
          disabled={isPending}
          className="mt-2"
        >
          {isPending ? t('saving') : t('save')}
        </Button>
      </CardContent>
    </Card>
  )
}
