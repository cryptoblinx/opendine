'use client'

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useRouter } from 'next/navigation'
import { useTranslations, useLocale } from 'next-intl'
import { api } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

type StatusFilter = 'open' | 'in_progress' | 'all' | 'resolved' | 'closed'

type TicketStatus = 'open' | 'in_progress' | 'resolved' | 'closed'
type TicketPriority = 'low' | 'normal' | 'high'

interface Ticket {
  id: string
  subject: string
  restaurant_name: string
  status: TicketStatus
  priority: TicketPriority
  message_count: number
  updated_at: string
}

const STATUS_COLOR: Record<string, string> = {
  open: 'bg-blue-100 text-blue-700',
  in_progress: 'bg-amber-100 text-amber-700',
  resolved: 'bg-green-100 text-green-700',
  closed: 'bg-slate-100 text-slate-600',
}
const PRIORITY_COLOR: Record<string, string> = {
  low: 'text-slate-400', normal: 'text-slate-600', high: 'text-red-600 font-semibold',
}
export default function AdminTicketsPage() {
  const router = useRouter()
  const tAdmin = useTranslations('admin')
  const locale = useLocale()
  const STATUS_LABEL: Record<string, string> = {
    open: tAdmin('statusOpen'), in_progress: tAdmin('statusInProgress'),
    resolved: tAdmin('statusResolved'), closed: tAdmin('statusClosed'),
  }
  const TABS: { key: StatusFilter; label: string }[] = [
    { key: 'open', label: tAdmin('tabOpen') },
    { key: 'in_progress', label: tAdmin('tabInProgress') },
    { key: 'all', label: tAdmin('tabAll') },
    { key: 'resolved', label: tAdmin('tabResolved') },
    { key: 'closed', label: tAdmin('tabClosed') },
  ]
  const [status, setStatus] = useState<StatusFilter>('open')

  const { data, isLoading } = useQuery({
    queryKey: ['admin-tickets', status],
    queryFn: () =>
      api.get('/support/admin/tickets', {
        params: { ...(status !== 'all' ? { status } : {}), size: 100 },
      }).then((r) => r.data),
  })

  const tickets: Ticket[] = data?.items ?? []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{tAdmin('ticketsTitle')}</h1>
        <p className="text-muted-foreground">{tAdmin('ticketsSubtitle')}</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{data?.total ?? 0} tickets</CardTitle>
          <div className="flex gap-1 rounded-lg bg-muted p-1 w-fit mt-2">
            {TABS.map(({ key, label }) => (
              <button key={key} onClick={() => setStatus(key)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                  status === key ? 'bg-background text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                }`}>
                {label}
              </button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">{tAdmin('loading')}</p>
          ) : tickets.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">{tAdmin('noTickets')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-start">
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colSubject')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colRestaurant')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colPriority')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colMessages')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colUpdated')}</th>
                    <th className="pb-3 font-medium text-muted-foreground">{tAdmin('colStatus')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {tickets.map((t) => (
                    <tr key={t.id} className="hover:bg-muted/30 cursor-pointer transition-colors"
                      onClick={() => router.push(`/admin/tickets/${t.id}`)}>
                      <td className="py-3 pe-4 font-medium">{t.subject}</td>
                      <td className="py-3 pe-4 text-muted-foreground">{t.restaurant_name}</td>
                      <td className={`py-3 pe-4 text-xs capitalize ${PRIORITY_COLOR[t.priority] ?? ''}`}>{t.priority}</td>
                      <td className="py-3 pe-4 text-muted-foreground">{t.message_count}</td>
                      <td className="py-3 pe-4 text-muted-foreground">{new Date(t.updated_at).toLocaleDateString(locale)}</td>
                      <td className="py-3">
                        <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS_COLOR[t.status] ?? ''}`}>
                          {STATUS_LABEL[t.status] ?? t.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
