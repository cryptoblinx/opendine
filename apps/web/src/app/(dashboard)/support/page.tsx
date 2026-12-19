'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useRouter } from 'next/navigation'
import { api, getErrorMessage } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { toast } from '@/hooks/use-toast'
import { Plus } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import { intlLocale } from '@/i18n/locales'

type TicketStatus = 'open' | 'in_progress' | 'resolved' | 'closed'
type TicketPriority = 'low' | 'normal' | 'high'

interface Ticket {
  id: string
  subject: string
  status: TicketStatus
  priority: TicketPriority
  message_count: number
  created_at: string
  updated_at: string
}

const STATUS_COLOR: Record<TicketStatus, string> = {
  open: 'bg-blue-100 text-blue-700',
  in_progress: 'bg-amber-100 text-amber-700',
  resolved: 'bg-green-100 text-green-700',
  closed: 'bg-slate-100 text-slate-600',
}

export default function SupportPage() {
  const t = useTranslations('support')
  const locale = intlLocale(useLocale())
  const router = useRouter()
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [priority, setPriority] = useState<TicketPriority>('normal')

  const { data, isLoading } = useQuery({
    queryKey: ['my-tickets'],
    queryFn: () => api.get('/support/tickets').then((r) => r.data),
  })

  const tickets: Ticket[] = data?.items ?? []

  const createMutation = useMutation({
    mutationFn: (vars: { subject: string; body: string; priority: TicketPriority }) =>
      api.post('/support/tickets', vars),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['my-tickets'] })
      setOpen(false)
      setSubject(''); setBody(''); setPriority('normal')
      router.push(`/support/${res.data.id}`)
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
          <p className="text-muted-foreground">{t('contactTeam')}</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="me-2 h-4 w-4" /> {t('newTicketButton')}
        </Button>
      </div>

      <Card>
        <CardHeader><CardTitle>{t('myTickets')}</CardTitle></CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">{t('loading')}</p>
          ) : tickets.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              {t('noTickets')}
            </p>
          ) : (
            <div className="divide-y">
              {tickets.map((ticket) => (
                <button
                  key={ticket.id}
                  className="flex w-full items-center justify-between py-3 hover:bg-muted/30 px-2 rounded transition-colors text-start"
                  onClick={() => router.push(`/support/${ticket.id}`)}
                >
                  <div>
                    <p className="font-medium text-sm">{ticket.subject}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {new Date(ticket.updated_at).toLocaleDateString(locale)} · {t('messageCount', { count: ticket.message_count })}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground">{t(`priority_${ticket.priority}`)}</span>
                    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS_COLOR[ticket.status]}`}>
                      {t(`status_${ticket.status}`)}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>{t('newTicket')}</DialogTitle></DialogHeader>
          <div className="space-y-4 py-2">
            <div className="space-y-1.5">
              <Label htmlFor="subject">{t('subject')}</Label>
              <Input id="subject" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder={t('subjectPlaceholder')} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="priority">{t('priority')}</Label>
              <select
                id="priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value as TicketPriority)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="low">{t('priority_low')}</option>
                <option value="normal">{t('priority_normal')}</option>
                <option value="high">{t('priority_high')}</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="body">{t('description')}</Label>
              <Textarea id="body" value={body} onChange={(e) => setBody(e.target.value)} rows={4} placeholder={t('descriptionPlaceholder')} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>{t('cancel')}</Button>
            <Button
              onClick={() => createMutation.mutate({ subject, body, priority })}
              disabled={!subject || !body || createMutation.isPending}
            >
              {createMutation.isPending ? t('sending') : t('sendTicket')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
