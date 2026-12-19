/* eslint-disable @next/next/no-img-element */
'use client'

import { useState } from 'react'
import { PlusCircle, Trash2, Upload } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useTakeawayCurrency } from '@/hooks/useMoney'
import { FALLBACK_CURRENCY } from '@/lib/money'

export interface DishDraft {
  name: string
  description: string
  price: string
  portions_total: string
  photo_url: string
  photoFile: File | null
}

const emptyDish = (): DishDraft => ({
  name: '', description: '', price: '', portions_total: '', photo_url: '', photoFile: null,
})

interface Props {
  onSubmit: (dishes: DishDraft[]) => void
  loading: boolean
}

export function MenuUploader({ onSubmit, loading }: Props) {
  const t = useTranslations('takeaway')
  const currency = useTakeawayCurrency() ?? FALLBACK_CURRENCY
  const [dishes, setDishes] = useState<DishDraft[]>([emptyDish()])

  const update = (i: number, field: keyof DishDraft, value: string | File | null) =>
    setDishes(prev => prev.map((d, idx) => idx === i ? { ...d, [field]: value } : d))

  const handlePhoto = (i: number, file: File | null) => {
    if (!file) return
    const url = URL.createObjectURL(file)
    update(i, 'photo_url', url)
    update(i, 'photoFile', file)
  }

  return (
    <div className="space-y-4">
      {dishes.map((dish, i) => (
        <div key={i} className="border border-gray-200 rounded-xl p-4 space-y-3 bg-white">
          <div className="flex items-center justify-between">
            <span className="font-medium text-gray-700">{t('uploaderDishLabel', { n: i + 1 })}</span>
            {dishes.length > 1 && (
              <button onClick={() => setDishes(d => d.filter((_, idx) => idx !== i))} className="text-red-400 hover:text-red-600">
                <Trash2 size={18} />
              </button>
            )}
          </div>

          <label className="block">
            {dish.photo_url ? (
              <img src={dish.photo_url} alt="" className="w-full h-40 object-cover rounded-lg cursor-pointer" />
            ) : (
              <div className="w-full h-40 border-2 border-dashed border-gray-300 rounded-lg flex flex-col items-center justify-center cursor-pointer hover:border-orange-400 transition-colors">
                <Upload size={24} className="text-gray-400 mb-2" />
                <span className="text-sm text-gray-500">{t('uploaderAddPhoto')}</span>
              </div>
            )}
            <input type="file" accept="image/*" className="hidden" onChange={e => handlePhoto(i, e.target.files?.[0] ?? null)} />
          </label>

          <input
            placeholder={t('uploaderDishName')}
            value={dish.name}
            onChange={e => update(i, 'name', e.target.value)}
            className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-400"
          />
          <input
            placeholder={t('uploaderDescription')}
            value={dish.description}
            onChange={e => update(i, 'description', e.target.value)}
            className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-400"
          />
          <div className="flex gap-3">
            <input
              placeholder={t('uploaderPrice', { currency })}
              type="number"
              step="0.5"
              min="0"
              value={dish.price}
              onChange={e => update(i, 'price', e.target.value)}
              className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-400"
            />
            <input
              placeholder={t('uploaderPortions')}
              type="number"
              min="1"
              value={dish.portions_total}
              onChange={e => update(i, 'portions_total', e.target.value)}
              className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-400"
            />
          </div>
        </div>
      ))}

      <button
        onClick={() => setDishes(d => [...d, emptyDish()])}
        className="w-full flex items-center justify-center gap-2 border-2 border-dashed border-orange-300 rounded-xl py-3 text-orange-500 hover:border-orange-500 hover:bg-orange-50 transition-colors"
      >
        <PlusCircle size={18} />
        {t('uploaderAddDish')}
      </button>

      <button
        onClick={() => onSubmit(dishes)}
        disabled={loading || dishes.some(d => !d.name || !d.price || !d.portions_total)}
        className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-semibold rounded-xl py-3 transition-colors"
      >
        {loading ? t('uploaderPublishing') : t('uploaderPublish')}
      </button>
    </div>
  )
}
