'use client'

import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'

export interface StatsData {
  order_count: number
  revenue: string
  avg_ticket: string
  top_dishes: { name: string; count: number; pct: number }[]
  daily_revenue: { date: string; revenue: string; orders: number }[]
}

export function useTakeawayStats(from?: string, to?: string) {
  return useQuery<StatsData>({
    queryKey: ['takeaway-stats', from, to],
    queryFn: async () => {
      const params = new URLSearchParams()
      if (from) params.set('from', from)
      if (to) params.set('to', to)
      const qs = params.toString()
      return api.get(`/orders/stats${qs ? `?${qs}` : ''}`).then(r => r.data)
    },
    staleTime: 2 * 60 * 1000,
  })
}
