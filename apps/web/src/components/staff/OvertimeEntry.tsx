'use client'

import { useState, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'

interface OvertimeEntryProps {
  restaurantId: string
  shiftId: string
  shiftStatus: string
  initialMinutes?: number | null
  initialType?: 'pay' | 'time_off' | null
}

export function OvertimeEntry({
  restaurantId,
  shiftId,
  shiftStatus,
  initialMinutes,
  initialType,
}: OvertimeEntryProps) {
  const t = useTranslations('compliance.overtime')
  const [minutes, setMinutes] = useState(initialMinutes != null ? String(initialMinutes) : '')
  const [type, setType] = useState<'pay' | 'time_off'>(initialType ?? 'pay')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    if (initialMinutes != null) {
      setMinutes(String(initialMinutes))
      setType(initialType ?? 'pay')
    }
  }, [initialMinutes, initialType])

  const saveMutation = useMutation({
    mutationFn: () =>
      api.patch(`/restaurants/${restaurantId}/shifts/${shiftId}/overtime`, {
        overtime_minutes: parseInt(minutes, 10),
        overtime_type: type,
      }),
    onSuccess: () => setSaved(true),
  })

  if (shiftStatus !== 'completed') return null

  const hasExisting = initialMinutes != null

  return (
    <div className="mt-4 pt-4 border-t border-stone-100">
      <p className="text-xs font-medium text-stone-400 uppercase tracking-wide mb-2">{t('title')}</p>
      <div className="flex items-center gap-2 flex-wrap">
        <input
          type="number"
          min="0"
          value={minutes}
          onChange={e => { setMinutes(e.target.value); setSaved(false) }}
          placeholder="0"
          className="w-20 border border-stone-200 rounded-xl px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-orange-500"
        />
        <select
          value={type}
          onChange={e => { setType(e.target.value as 'pay' | 'time_off'); setSaved(false) }}
          className="border border-stone-200 rounded-xl px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-orange-500 bg-white"
        >
          <option value="pay">{t('type.pay')}</option>
          <option value="time_off">{t('type.time_off')}</option>
        </select>
        <button
          onClick={() => saveMutation.mutate()}
          disabled={!minutes || saveMutation.isPending}
          className="bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white text-sm font-semibold px-4 py-2 rounded-xl transition-colors"
        >
          {hasExisting ? t('update') : t('save')}
        </button>
        {saved && <span className="text-xs text-emerald-600">{t('saveSuccess')}</span>}
      </div>
    </div>
  )
}
