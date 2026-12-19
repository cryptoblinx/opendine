'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { useTranslations } from 'next-intl'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { Restaurant } from '@opendine/types'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { isBlankTaxId, normalizeTaxId } from '@/lib/taxId'

export default function TakeawaySettingsPage() {
  const router = useRouter()
  const t = useTranslations('takeaway')
  const user = useAuthStore(state => state.user)
  const clearAuth = useAuthStore(state => state.clearAuth)
  const { data: bars } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'takeaway'],
    queryFn: () =>
      api.get('/restaurants/me', { params: { restaurant_type: 'takeaway' } }).then(r => r.data),
  })
  const bar = bars?.[0]

  function handleLogout() {
    clearAuth()
    router.push('/login')
  }


  return (
    <div className="p-4 space-y-4">
      <h1 className="text-xl font-bold text-stone-900 mt-4">{t('settingsTitle')}</h1>

      {/* Account card */}
      <div className="bg-white rounded-2xl border border-stone-100 p-4 space-y-3">
        <p className="text-xs font-semibold text-stone-400 uppercase tracking-wide">{t('accountCard')}</p>
        <div>
          <p className="text-xs text-stone-400">{t('accountName')}</p>
          <p className="font-medium text-stone-900">{user?.full_name}</p>
        </div>
        <div>
          <p className="text-xs text-stone-400">{t('accountEmail')}</p>
          <p className="text-sm text-stone-600">{user?.email}</p>
        </div>
      </div>

      {bar && <TaxIdCard restaurantId={bar.id} taxId={bar.tax_id ?? null} />}


      {/* Discovery hint */}
      <div className="bg-orange-50 rounded-2xl border border-orange-100 p-4">
        <p className="text-xs font-semibold text-orange-600 mb-1">{t('discoveryHintTitle')}</p>
        <p className="text-xs text-stone-500">{t('discoveryHintDesc')}</p>
      </div>

      <button
        onClick={handleLogout}
        className="w-full border border-stone-200 text-stone-600 rounded-full py-3 text-sm font-medium hover:border-stone-300 transition-colors"
      >
        {t('logoutButton')}
      </button>
    </div>
  )
}

type TaxIdCardProps = {
  restaurantId: string
  taxId: string | null
}

// The business's tax id: optional and free-form. A blank value clears it.
function TaxIdCard({ restaurantId, taxId }: TaxIdCardProps) {
  const t = useTranslations('takeaway')
  const qc = useQueryClient()
  const [draft, setDraft] = useState(taxId ?? '')
  const [message, setMessage] = useState<{ isError: boolean; text: string } | null>(null)

  const save = useMutation({
    mutationFn: (value: string) => api.patch(`/restaurants/${restaurantId}`, { tax_id: value }),
    onSuccess: (_, value) => {
      setDraft(value)
      setMessage({ isError: false, text: t('taxIdSaved') })
      qc.invalidateQueries({ queryKey: ['my-restaurants'] })
    },
    onError: () => setMessage({ isError: true, text: t('taxIdSaveError') }),
  })

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const normalized = isBlankTaxId(draft) ? '' : normalizeTaxId(draft)
    if (normalized === null) {
      setMessage({ isError: true, text: t('signupTaxIdInvalid') })
      return
    }
    setMessage(null)
    save.mutate(normalized)
  }

  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-2xl border border-stone-100 p-4 space-y-3">
      <p className="text-xs font-semibold text-stone-400 uppercase tracking-wide">{t('taxIdCard')}</p>
      <div>
        <label htmlFor="tax_id" className="text-xs text-stone-400">{t('signupTaxId')}</label>
        <input
          id="tax_id"
          value={draft}
          onChange={e => setDraft(e.target.value)}
                    autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          className="mt-1 w-full px-3 py-2 rounded-xl border border-stone-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-orange-400 focus:border-transparent"
        />
      </div>
      {message && (
        <p role="status" className={`text-xs ${message.isError ? 'text-red-500' : 'text-green-600'}`}>
          {message.text}
        </p>
      )}
      <button
        type="submit"
        disabled={save.isPending}
        className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white rounded-full py-2.5 text-sm font-bold transition-colors"
      >
        {t('taxIdSave')}
      </button>
    </form>
  )
}
