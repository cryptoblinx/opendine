'use client'

import { useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'

interface PinModalProps {
  restaurantId: string
  staffId: string
  staffName: string
  onSuccess: () => void
  onClose: () => void
}

export function PinModal({ restaurantId, staffId, staffName, onSuccess, onClose }: PinModalProps) {
  const t = useTranslations('compliance.pin.modal')
  const tCommon = useTranslations('common')
  const [digits, setDigits] = useState(['', '', '', ''])
  const [error, setError] = useState('')
  const ref0 = useRef<HTMLInputElement>(null)
  const ref1 = useRef<HTMLInputElement>(null)
  const ref2 = useRef<HTMLInputElement>(null)
  const ref3 = useRef<HTMLInputElement>(null)
  const refs = [ref0, ref1, ref2, ref3]

  const saveMutation = useMutation({
    mutationFn: () =>
      api.post(`/restaurants/${restaurantId}/staff/${staffId}/pin`, { pin: digits.join('') }),
    onSuccess: () => onSuccess(),
    onError: () => setError(t('digitsOnly')),
  })

  function handleDigit(index: number, value: string) {
    if (!/^\d?$/.test(value)) return
    const next = [...digits]
    next[index] = value
    setDigits(next)
    if (value && index < 3) refs[index + 1].current?.focus()
  }

  function handleKeyDown(index: number, e: React.KeyboardEvent) {
    if (e.key === 'Backspace' && !digits[index] && index > 0) {
      refs[index - 1].current?.focus()
    }
  }

  const pinComplete = digits.every((d) => d !== '')

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-sm mx-4 text-center">
        <h3 className="text-lg font-semibold text-stone-900 mb-6">
          {t('title', { name: staffName })}
        </h3>
        <div className="flex justify-center gap-3 mb-6">
          {digits.map((d, i) => (
            <input
              key={i}
              ref={refs[i]}
              type="text"
              inputMode="numeric"
              maxLength={1}
              value={d}
              onChange={(e) => handleDigit(i, e.target.value)}
              onKeyDown={(e) => handleKeyDown(i, e)}
              className="w-12 h-14 text-center text-2xl font-bold border-2 border-stone-200 rounded-xl outline-none focus:border-orange-500 transition-colors"
            />
          ))}
        </div>
        {error && <p className="text-xs text-red-500 mb-3">{error}</p>}
        <div className="flex gap-2">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-xl border border-stone-200 text-sm text-stone-600"
          >
            {tCommon('cancel')}
          </button>
          <button
            onClick={() => saveMutation.mutate()}
            disabled={!pinComplete || saveMutation.isPending}
            className="flex-1 py-2.5 rounded-xl bg-orange-500 text-white text-sm font-semibold disabled:opacity-40"
          >
            {t('save')}
          </button>
        </div>
      </div>
    </div>
  )
}
