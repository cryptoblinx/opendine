'use client'

import { useQuery } from '@tanstack/react-query'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { CorrectionsInbox } from '@/components/staff/CorrectionsInbox'
import { ItssTokens } from '@/components/staff/ItssTokens'

export default function CumplimientoPage() {
  const { user } = useAuthStore()

  const { data: restaurants } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
    enabled: !!user,
  })

  const restaurantId: string | undefined = restaurants?.[0]?.id

  if (!restaurantId) {
    return <div className="p-6 text-stone-400 text-sm">Cargando…</div>
  }

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <CorrectionsInbox restaurantId={restaurantId} />
      <ItssTokens restaurantId={restaurantId} />
    </div>
  )
}
