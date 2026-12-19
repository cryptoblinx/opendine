'use client'

import { useEffect, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { RefreshCw, Bell } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'
import { useOrderAlert, requestNotificationPermission } from '@/hooks/useOrderAlert'
import type { TakeawayOrder } from '@opendine/types'
import { useMoneyFormatter, useTakeawayCurrency } from '@/hooks/useMoney'

function OrderCard({ order, onStatusChange, t, money }: {
  order: TakeawayOrder
  onStatusChange: (id: string, status: string) => void
  t: (key: string) => string
  money: (amount: number | string) => string
}) {
  const borderColor = order.status === 'pending' ? 'border-s-orange-400'
    : order.status === 'ready' ? 'border-s-green-400' : 'border-s-stone-200'

  const statusLabel =
    order.status === 'pending' ? t('statusPending') :
    order.status === 'ready' ? t('statusReady') :
    order.status === 'picked_up' ? t('statusPickedUp') : t('statusCancelled')

  return (
    <div className={`bg-white rounded-2xl border border-stone-100 border-s-4 ${borderColor} p-4 shadow-sm`}>
      <div className="flex items-start justify-between mb-2">
        <div>
          <span className={`text-2xl font-bold font-mono ${order.status === 'ready' ? 'text-green-500' : 'text-orange-500'}`}>
            #{order.order_number}
          </span>
          <p className="text-sm font-semibold text-stone-900">{order.customer_name}</p>
        </div>
        <div className="text-end">
          <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${
            order.status === 'pending' ? 'bg-orange-100 text-orange-700' :
            order.status === 'ready' ? 'bg-green-100 text-green-700' :
            'bg-stone-100 text-stone-500'
          }`}>
            {statusLabel}
          </span>
          {order.pickup_time && (
            <p className="text-xs text-stone-400 mt-1">⏰ {order.pickup_time}</p>
          )}
        </div>
      </div>

      <p className="text-xs text-stone-500 mb-3">
        {order.items.map(i => `${i.quantity}x ${i.name}`).join(' · ')}
      </p>
      {order.notes && (
        <p className="text-xs text-stone-400 italic mb-2">&quot;{order.notes}&quot;</p>
      )}

      <div className="flex items-center justify-between">
        <span className="text-sm font-bold text-stone-900">{money(order.total_price)}</span>
        {order.status === 'pending' && (
          <button
            onClick={() => onStatusChange(order.id, 'ready')}
            className="bg-green hover:opacity-90 text-white text-xs font-bold rounded-full px-4 py-2"
          >
            {t('markReadyButton')}
          </button>
        )}
        {order.status === 'ready' && (
          <button
            onClick={() => onStatusChange(order.id, 'picked_up')}
            className="border border-stone-200 text-stone-600 text-xs font-medium rounded-full px-4 py-2"
          >
            {t('markPickedUpButton')}
          </button>
        )}
      </div>
    </div>
  )
}

export default function TakeawayPedidosPage() {
  const t = useTranslations('takeaway')
  const qc = useQueryClient()
  const money = useMoneyFormatter(useTakeawayCurrency())
  const [isDemoMode, setIsDemoMode] = useState(false)

  useEffect(() => {
    setIsDemoMode(localStorage.getItem('demo_mode') === 'true')
  }, [])

  const { data: orders = [], isLoading, refetch } = useQuery<TakeawayOrder[]>({
    queryKey: ['takeaway-orders'],
    queryFn: () => api.get('/api/v1/takeaway-orders').then(r => r.data),
    refetchInterval: 5_000,
  })

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch(`/api/v1/takeaway-orders/${id}/status`, { status }).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['takeaway-orders'] }),
  })

  const simulateOrder = useMutation({
    mutationFn: () => api.post('/api/v1/demo/simulate-order').then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['takeaway-orders'] }),
  })

  const active = orders.filter(o => o.status === 'pending' || o.status === 'ready')
  const done = orders.filter(o => o.status === 'picked_up' || o.status === 'cancelled')

  useOrderAlert(active.length)
  useEffect(() => { requestNotificationPermission() }, [])

  return (
    <div className="p-4 space-y-4">
      {isDemoMode && (
        <div className="bg-orange-50 border border-orange-200 rounded-2xl p-3 flex items-center justify-between gap-3">
          <div>
            <p className="text-xs font-bold text-orange-700">{t('demoModeTitle')}</p>
            <p className="text-xs text-orange-500">{t('demoModeDesc')}</p>
          </div>
          <button
            onClick={() => simulateOrder.mutate()}
            disabled={simulateOrder.isPending}
            className="shrink-0 bg-orange-500 text-white text-xs font-bold rounded-full px-4 py-2 disabled:opacity-60 flex items-center gap-1.5"
          >
            <Bell size={11} />
            {simulateOrder.isPending ? '…' : t('demoSimulate')}
          </button>
        </div>
      )}

      <div className="flex items-center justify-between mt-2">
        <div>
          <h1 className="text-lg font-bold text-stone-900">{t('ordersTitle')}</h1>
          <p className="text-xs text-stone-400">{t('ordersTodayCount', { count: orders.length })}</p>
        </div>
        <div className="flex items-center gap-2">
          {typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'default' && (
            <button
              onClick={requestNotificationPermission}
              className="flex items-center gap-1 text-xs text-orange-500 font-medium border border-orange-200 rounded-full px-3 py-1.5"
            >
              <Bell size={12} /> Activar alertas
            </button>
          )}
          <button
            onClick={() => refetch()}
            className="w-9 h-9 rounded-full border border-stone-200 flex items-center justify-center text-stone-400"
          >
            <RefreshCw size={15} />
          </button>
        </div>
      </div>

      {isLoading && (
        <div className="space-y-3">
          {[1, 2].map(i => <div key={i} className="h-28 bg-stone-100 rounded-2xl animate-pulse" />)}
        </div>
      )}

      {!isLoading && active.length > 0 && (
        <div className="space-y-3">
          <p className="text-xs font-semibold text-stone-500 uppercase tracking-wider">
            {t('inKitchenLabel')}{' '}
            <span className="bg-orange-500 text-white text-[10px] px-2 py-0.5 rounded-full">{active.length}</span>
          </p>
          {active.map(order => (
            <OrderCard
              key={order.id}
              order={order}
              onStatusChange={(id, status) => updateStatus.mutate({ id, status })}
              t={t as (key: string) => string}
              money={money}
            />
          ))}
        </div>
      )}

      {!isLoading && done.length > 0 && (
        <details>
          <summary className="text-xs text-stone-400 cursor-pointer py-2 select-none">
            {t('viewCompleted', { count: done.length })}
          </summary>
          <div className="space-y-2 mt-2">
            {done.map(order => (
              <OrderCard
                key={order.id}
                order={order}
                onStatusChange={(id, status) => updateStatus.mutate({ id, status })}
                t={t as (key: string) => string}
                money={money}
              />
            ))}
          </div>
        </details>
      )}

      {!isLoading && orders.length === 0 && (
        <div className="text-center py-16">
          <p className="text-4xl mb-3">📦</p>
          <p className="text-stone-400 text-sm">{t('noOrdersToday')}</p>
        </div>
      )}
    </div>
  )
}
