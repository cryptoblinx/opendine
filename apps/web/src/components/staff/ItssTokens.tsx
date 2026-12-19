'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'

interface ItssToken {
  id: string
  label: string
  created_at: string
  last_used_at: string | null
  expires_at: string | null
}

interface ItssTokensProps {
  restaurantId: string
}

export function ItssTokens({ restaurantId }: ItssTokensProps) {
  const t = useTranslations('compliance.itss')
  const tCommon = useTranslations('common')
  const [showModal, setShowModal] = useState(false)
  const [newToken, setNewToken] = useState<string | null>(null)
  const [label, setLabel] = useState('')
  const [labelError, setLabelError] = useState('')
  const [copied, setCopied] = useState(false)
  const [confirmedCopy, setConfirmedCopy] = useState(false)
  const queryClient = useQueryClient()

  const { data: tokens = [] } = useQuery<ItssToken[]>({
    queryKey: ['itss-tokens', restaurantId],
    queryFn: () => api.get(`/restaurants/${restaurantId}/inspection-tokens`).then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: (lbl: string) =>
      api
        .post(`/restaurants/${restaurantId}/inspection-tokens`, { label: lbl })
        .then((r) => r.data),
    onSuccess: (data) => {
      setNewToken(data.token)
      queryClient.invalidateQueries({ queryKey: ['itss-tokens', restaurantId] })
    },
  })

  function handleCreate() {
    if (!label.trim()) {
      setLabelError(t('modal.labelRequired'))
      return
    }
    setLabelError('')
    createMutation.mutate(label.trim())
  }

  function handleCopy() {
    if (newToken) {
      navigator.clipboard.writeText(newToken)
      setCopied(true)
    }
  }

  function handleClose() {
    setShowModal(false)
    setLabel('')
    setNewToken(null)
    setCopied(false)
    setConfirmedCopy(false)
    setLabelError('')
  }

  return (
    <div className="mt-10">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-stone-900">{t('title')}</h2>
        <button
          onClick={() => setShowModal(true)}
          className="bg-orange-500 hover:bg-orange-600 text-white text-sm font-semibold px-4 py-2 rounded-full transition-colors"
        >
          + {t('newToken')}
        </button>
      </div>

      {tokens.length === 0 ? (
        <p className="text-sm text-stone-400">{t('empty')}</p>
      ) : (
        <div className="rounded-xl border border-stone-100 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-stone-100 bg-stone-50">
                {(['label', 'created', 'lastUsed', 'expires'] as const).map((col) => (
                  <th
                    key={col}
                    className="px-4 py-3 text-start text-xs font-medium text-stone-400 uppercase tracking-wide"
                  >
                    {t(`columns.${col}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {tokens.map((tok) => (
                <tr key={tok.id} className="border-b border-stone-50">
                  <td className="px-4 py-3 font-medium text-stone-900">{tok.label}</td>
                  <td className="px-4 py-3 text-stone-500">
                    {new Date(tok.created_at).toLocaleDateString(undefined)}
                  </td>
                  <td className="px-4 py-3 text-stone-400">
                    {tok.last_used_at
                      ? new Date(tok.last_used_at).toLocaleDateString(undefined)
                      : '—'}
                  </td>
                  <td className="px-4 py-3 text-stone-400">
                    {tok.expires_at
                      ? new Date(tok.expires_at).toLocaleDateString(undefined)
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-md mx-4">
            {!newToken ? (
              <>
                <h3 className="text-lg font-semibold text-stone-900 mb-4">{t('modal.title')}</h3>
                <input
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder={t('modal.labelPlaceholder')}
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-orange-500 mb-1"
                />
                {labelError && <p className="text-xs text-red-500 mb-3">{labelError}</p>}
                <div className="flex gap-2 mt-4">
                  <button
                    onClick={handleClose}
                    className="flex-1 py-2.5 rounded-xl border border-stone-200 text-sm text-stone-600"
                  >
                    {tCommon('cancel')}
                  </button>
                  <button
                    onClick={handleCreate}
                    disabled={createMutation.isPending}
                    className="flex-1 py-2.5 rounded-xl bg-orange-500 text-white text-sm font-semibold disabled:opacity-50"
                  >
                    {t('modal.create')}
                  </button>
                </div>
              </>
            ) : (
              <>
                <h3 className="text-lg font-semibold text-stone-900 mb-2">{t('modal.title')}</h3>
                <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 mb-4">
                  <p className="text-sm text-amber-800 font-medium mb-2">
                    ⚠️ {t('modal.copyWarning')}
                  </p>
                  <div className="flex items-center gap-2">
                    <code className="flex-1 text-xs bg-white border border-amber-200 rounded-lg px-3 py-2 font-mono break-all">
                      {newToken}
                    </code>
                    <button
                      onClick={handleCopy}
                      className="text-sm bg-amber text-white px-3 py-2 rounded-lg font-medium shrink-0"
                    >
                      {copied ? t('modal.copied') : t('modal.copyToken')}
                    </button>
                  </div>
                </div>
                <button
                  onClick={() => setConfirmedCopy(true)}
                  disabled={!copied}
                  className="w-full py-2.5 rounded-xl bg-emerald-500 disabled:opacity-40 text-white text-sm font-semibold"
                >
                  {t('modal.confirmCopied')}
                </button>
                {confirmedCopy && (
                  <button
                    onClick={handleClose}
                    className="w-full mt-2 py-2.5 rounded-xl border border-stone-200 text-sm text-stone-600"
                  >
                    {tCommon('close')}
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
