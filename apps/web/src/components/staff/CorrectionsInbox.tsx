'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'

type Status = 'pending' | 'approved' | 'rejected'
type CorrectionsFilter = 'all' | Status

interface Correction {
  id: string
  employee_name: string
  field: 'clock_in' | 'clock_out' | 'notes'
  old_value: string | null
  new_value: string
  reason: string
  proposed_by_name: string
  created_at: string
  status: Status
}

interface CorrectionsInboxProps {
  restaurantId: string
}

function formatFieldValue(field: string, value: string | null): string {
  if (!value) return '—'
  if (field === 'notes') return value
  try {
    return new Date(value).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
  } catch {
    return value
  }
}

function formatRelative(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 60) return `hace ${mins}m`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `hace ${hrs}h`
  return `hace ${Math.floor(hrs / 24)}d`
}

export function CorrectionsInbox({ restaurantId }: CorrectionsInboxProps) {
  const t = useTranslations('compliance.corrections')
  const [filter, setFilter] = useState<CorrectionsFilter>('pending')
  const queryClient = useQueryClient()

  const { data: corrections = [], isLoading } = useQuery<Correction[]>({
    queryKey: ['corrections', restaurantId, filter],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/corrections${filter !== 'all' ? `?status=${filter}` : ''}`)
        .then((r) => r.data),
  })

  const approveMutation = useMutation({
    mutationFn: (id: string) =>
      api.post(`/restaurants/${restaurantId}/corrections/${id}/approve`),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: ['corrections', restaurantId, filter] })
      const prev = queryClient.getQueryData<Correction[]>(['corrections', restaurantId, filter])
      queryClient.setQueryData<Correction[]>(
        ['corrections', restaurantId, filter],
        (old) => old?.map((c) => (c.id === id ? { ...c, status: 'approved' } : c)) ?? []
      )
      return { prev }
    },
    onError: (_err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(['corrections', restaurantId, filter], ctx.prev)
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['corrections', restaurantId] }),
  })

  const rejectMutation = useMutation({
    mutationFn: (id: string) =>
      api.post(`/restaurants/${restaurantId}/corrections/${id}/reject`),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: ['corrections', restaurantId, filter] })
      const prev = queryClient.getQueryData<Correction[]>(['corrections', restaurantId, filter])
      queryClient.setQueryData<Correction[]>(
        ['corrections', restaurantId, filter],
        (old) => old?.map((c) => (c.id === id ? { ...c, status: 'rejected' } : c)) ?? []
      )
      return { prev }
    },
    onError: (_err, _id, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(['corrections', restaurantId, filter], ctx.prev)
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['corrections', restaurantId] }),
  })

  const filters: CorrectionsFilter[] = ['pending', 'all', 'approved', 'rejected']

  return (
    <div>
      <h2 className="text-lg font-semibold text-stone-900 mb-4">{t('title')}</h2>

      <div className="flex gap-2 mb-4">
        {filters.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
              filter === f
                ? 'bg-orange-500 text-white'
                : 'bg-stone-100 text-stone-600 hover:bg-stone-200'
            }`}
          >
            {t(`filter.${f}`)}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="text-stone-400 text-sm py-8 text-center">Cargando…</div>
      ) : corrections.length === 0 ? (
        <div className="flex flex-col items-center py-16 text-stone-400">
          <div className="text-3xl mb-2">✓</div>
          <p className="text-sm">{t('empty')}</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-stone-100">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-stone-100 bg-stone-50">
                {(
                  [
                    'employee',
                    'field',
                    'change',
                    'reason',
                    'proposedBy',
                    'date',
                    'status',
                  ] as const
                ).map((col) => (
                  <th
                    key={col}
                    className="px-4 py-3 text-start text-xs font-medium text-stone-400 uppercase tracking-wide"
                  >
                    {t(`columns.${col}`)}
                  </th>
                ))}
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {corrections.map((c) => (
                <tr key={c.id} className="border-b border-stone-50 hover:bg-stone-50/50">
                  <td className="px-4 py-3 font-medium text-stone-900">{c.employee_name}</td>
                  <td className="px-4 py-3 text-stone-600">{t(`fieldLabels.${c.field}`)}</td>
                  <td className="px-4 py-3 text-stone-600">
                    <span className="text-stone-400">{formatFieldValue(c.field, c.old_value)}</span>
                    {' → '}
                    <span className="font-medium">{formatFieldValue(c.field, c.new_value)}</span>
                  </td>
                  <td className="px-4 py-3 text-stone-500 max-w-[180px]">
                    <span title={c.reason} className="truncate block">
                      {c.reason.length > 60 ? `${c.reason.slice(0, 60)}…` : c.reason}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-stone-500">{c.proposed_by_name}</td>
                  <td className="px-4 py-3 text-stone-400 whitespace-nowrap">
                    {formatRelative(c.created_at)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.status} t={t} />
                  </td>
                  <td className="px-4 py-3">
                    {c.status === 'pending' && (
                      <div className="flex gap-1">
                        <button
                          onClick={() => approveMutation.mutate(c.id)}
                          disabled={approveMutation.isPending}
                          className="text-xs bg-emerald-50 text-emerald-700 hover:bg-emerald-100 disabled:opacity-50 px-2 py-1 rounded-lg font-medium"
                        >
                          ✓ {t('approve')}
                        </button>
                        <button
                          onClick={() => rejectMutation.mutate(c.id)}
                          disabled={rejectMutation.isPending}
                          className="text-xs bg-red-50 text-red-700 hover:bg-red-100 disabled:opacity-50 px-2 py-1 rounded-lg font-medium"
                        >
                          ✗ {t('reject')}
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function StatusBadge({
  status,
  t,
}: {
  status: Status
  t: ReturnType<typeof useTranslations>
}) {
  const colors: Record<Status, string> = {
    pending: 'bg-amber-50 text-amber-700',
    approved: 'bg-emerald-50 text-emerald-700',
    rejected: 'bg-red-50 text-red-700',
  }
  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${colors[status]}`}>
      {t(`status.${status}`)}
    </span>
  )
}
