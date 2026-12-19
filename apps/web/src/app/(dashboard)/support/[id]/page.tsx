'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { api, getErrorMessage } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/hooks/use-toast'
import { useLocale, useTranslations } from 'next-intl'
import { intlLocale } from '@/i18n/locales'

type TicketStatus = 'open' | 'in_progress' | 'resolved' | 'closed'
type TicketPriority = 'low' | 'normal' | 'high'

interface Message {
  id: string
  author_name: string
  body: string
  is_internal: boolean
  created_at: string
}

interface TicketDetail {
  id: string
  subject: string
  status: TicketStatus
  priority: TicketPriority
  messages: Message[]
}

export default function TicketDetailPage() {
  const t = useTranslations('support')
  const locale = intlLocale(useLocale())
  const { id } = useParams<{ id: string }>()
  const qc = useQueryClient()
  const [reply, setReply] = useState('')

  const { data: ticket, isLoading } = useQuery<TicketDetail>({
    queryKey: ['ticket', id],
    queryFn: () => api.get(`/support/tickets/${id}`).then((r) => r.data),
  })

  const replyMutation = useMutation({
    mutationFn: (body: string) => api.post(`/support/tickets/${id}/messages`, { body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['ticket', id] })
      qc.invalidateQueries({ queryKey: ['my-tickets'] })
      setReply('')
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  if (isLoading) return <p className="py-8 text-center text-sm text-muted-foreground">{t('loading')}</p>
  if (!ticket) return <p className="py-8 text-center text-sm text-muted-foreground">{t('ticketNotFound')}</p>

  const isClosed = ticket.status === 'resolved' || ticket.status === 'closed'

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <Link href="/support" className="text-sm text-muted-foreground hover:text-foreground">{t('backToSupport')}</Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{ticket.subject}</h1>
        <p className="text-sm text-muted-foreground mt-1">{t('statusLabel')} {t(`status_${ticket.status}`)}</p>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-base">{t('conversation')}</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          {ticket.messages.map((m) => (
            <div key={m.id} className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold">{m.author_name}</span>
                <span className="text-xs text-muted-foreground">{new Date(m.created_at).toLocaleString(locale)}</span>
              </div>
              <p className="text-sm whitespace-pre-wrap rounded-lg bg-muted/50 px-4 py-3">{m.body}</p>
            </div>
          ))}

          {!isClosed ? (
            <div className="space-y-2 pt-4 border-t">
              <Textarea value={reply} onChange={(e) => setReply(e.target.value)} rows={3} placeholder={t('replyPlaceholder')} />
              <div className="flex justify-end">
                <Button onClick={() => replyMutation.mutate(reply)} disabled={!reply || replyMutation.isPending}>
                  {replyMutation.isPending ? t('sending') : t('reply')}
                </Button>
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground text-center pt-4 border-t">{t('ticketClosed')}</p>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
