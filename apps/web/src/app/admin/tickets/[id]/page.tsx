'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { useTranslations, useLocale } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { toast } from '@/hooks/use-toast'
import { Send, Lock } from 'lucide-react'

type TicketStatus = 'open' | 'in_progress' | 'resolved' | 'closed'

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
  priority: string
  restaurant_name: string
  messages: Message[]
}

const PRIORITY_COLOR: Record<string, string> = {
  low:      'var(--ink-3)',
  medium:   'var(--amber)',
  high:     'var(--red)',
  urgent:   'var(--red)',
}

function BubbleTime({ ts, locale }: { ts: string; locale: string }) {
  return (
    <span style={{ fontSize: 10.5, color: 'var(--ink-3)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
      {new Date(ts).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })}
    </span>
  )
}

export default function AdminTicketDetailPage() {
  const { id } = useParams<{ id: string }>()
  const qc = useQueryClient()
  const tAdmin = useTranslations('admin')
  const locale = useLocale()
  const [reply, setReply] = useState('')
  const [isInternal, setIsInternal] = useState(false)

  const STATUS_OPTIONS: { key: TicketStatus; label: string }[] = [
    { key: 'open',        label: tAdmin('statusOpen')       },
    { key: 'in_progress', label: tAdmin('statusInProgress') },
    { key: 'resolved',    label: tAdmin('statusResolved')   },
    { key: 'closed',      label: tAdmin('statusClosed')     },
  ]

  const { data: ticket, isLoading } = useQuery<TicketDetail>({
    queryKey: ['admin-ticket', id],
    queryFn: () => api.get(`/support/tickets/${id}`).then((r) => r.data),
  })

  const replyMutation = useMutation({
    mutationFn: (vars: { body: string; is_internal: boolean }) =>
      api.post(`/support/tickets/${id}/messages`, vars),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-ticket', id] })
      qc.invalidateQueries({ queryKey: ['admin-tickets'] })
      setReply('')
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const statusMutation = useMutation({
    mutationFn: (status: TicketStatus) => api.patch(`/support/admin/tickets/${id}`, { status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-ticket', id] })
      qc.invalidateQueries({ queryKey: ['admin-tickets'] })
      toast({ title: tAdmin('statusUpdated') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  if (isLoading) {
    return (
      <p style={{ textAlign: 'center', padding: '48px 0', fontSize: 13, color: 'var(--ink-3)' }}>
        {tAdmin('loading')}
      </p>
    )
  }
  if (!ticket) {
    return (
      <p style={{ textAlign: 'center', padding: '48px 0', fontSize: 13, color: 'var(--ink-3)' }}>
        {tAdmin('ticketNotFound')}
      </p>
    )
  }

  return (
    <div style={{ maxWidth: 720, display: 'flex', flexDirection: 'column', gap: 24 }}>

      {/* ── Back + header ── */}
      <div>
        <Link
          href="/admin/tickets"
          style={{ fontSize: 12.5, color: 'var(--ink-3)', fontFamily: 'var(--font-mono)', textDecoration: 'none' }}
        >
          {tAdmin('backToTickets')}
        </Link>
        <h1
          className="font-serif"
          style={{ fontSize: 22, fontWeight: 500, letterSpacing: '-.02em', color: 'var(--ink)', marginTop: 8, marginBottom: 4 }}
        >
          {ticket.subject}
        </h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 12.5, color: 'var(--ink-3)' }}>{ticket.restaurant_name}</span>
          <span style={{ fontSize: 11, color: PRIORITY_COLOR[ticket.priority] ?? 'var(--ink-3)', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '.07em' }}>
            {ticket.priority}
          </span>
        </div>
      </div>

      {/* ── Status pills ── */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 11.5, color: 'var(--ink-3)', marginInlineEnd: 4 }}>{tAdmin('statusLabel')}</span>
        {STATUS_OPTIONS.map(({ key, label }) => {
          const active = ticket.status === key
          return (
            <button
              key={key}
              onClick={() => !active && statusMutation.mutate(key)}
              disabled={active || statusMutation.isPending}
              style={{
                padding: '4px 12px',
                borderRadius: 99,
                fontSize: 12,
                fontWeight: active ? 600 : 400,
                cursor: active ? 'default' : 'pointer',
                border: active ? 'none' : '.5px solid var(--line)',
                background: active ? 'var(--accent)' : 'transparent',
                color: active ? '#fff' : 'var(--ink-3)',
                transition: 'all 180ms',
                opacity: statusMutation.isPending && !active ? .5 : 1,
              }}
            >
              {label}
            </button>
          )
        })}
      </div>

      {/* ── Chat thread ── */}
      <div
        style={{
          background: 'var(--paper)',
          border: '.5px solid var(--line)',
          borderRadius: 14,
          overflow: 'hidden',
        }}
      >
        {/* Thread header */}
        <div
          style={{
            padding: '14px 18px',
            borderBottom: '.5px solid var(--line)',
          }}
        >
          <p style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink)' }}>
            {tAdmin('conversation', { count: ticket.messages.length })}
          </p>
        </div>

        {/* Bubble list */}
        <div style={{ padding: '16px 18px', display: 'flex', flexDirection: 'column', gap: 12 }}>
          {ticket.messages.length === 0 && (
            <p style={{ textAlign: 'center', fontSize: 13, color: 'var(--ink-3)', padding: '16px 0' }}>
              {tAdmin('noMessages')}
            </p>
          )}
          {ticket.messages.map((m, idx) => {
            const isAdmin = m.author_name.toLowerCase().includes('admin') 
            const showDate =
              idx === 0 ||
              new Date(m.created_at).toDateString() !==
                new Date(ticket.messages[idx - 1].created_at).toDateString()

            return (
              <div key={m.id}>
                {showDate && (
                  <div style={{ textAlign: 'center', marginBottom: 8 }}>
                    <span
                      style={{
                        fontSize: 10.5,
                        color: 'var(--ink-3)',
                        fontFamily: 'var(--font-mono)',
                        background: 'var(--line-2)',
                        borderRadius: 99,
                        padding: '2px 10px',
                      }}
                    >
                      {new Date(m.created_at).toLocaleDateString(locale, { weekday: 'short', day: 'numeric', month: 'short' })}
                    </span>
                  </div>
                )}

                {/* Internal note — full-width yellow */}
                {m.is_internal ? (
                  <div
                    style={{
                      padding: '10px 14px',
                      borderRadius: 10,
                      background: 'color-mix(in oklab, var(--amber) 8%, var(--paper))',
                      border: '.5px solid color-mix(in oklab, var(--amber) 30%, var(--line))',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 5, marginBottom: 6 }}>
                      <Lock className="h-3 w-3" style={{ color: 'var(--amber)', flexShrink: 0 }} />
                      <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--amber)', textTransform: 'uppercase', letterSpacing: '.06em' }}>
                        {tAdmin('internalNote')}
                      </span>
                      <span style={{ fontSize: 11.5, color: 'var(--ink-3)', marginInlineStart: 4 }}>{m.author_name}</span>
                      <BubbleTime ts={m.created_at} locale={locale} />
                    </div>
                    <p style={{ fontSize: 13.5, color: 'var(--ink-2)', lineHeight: 1.55, whiteSpace: 'pre-wrap' }}>
                      {m.body}
                    </p>
                  </div>
                ) : (
                  /* Chat bubble — right=admin, left=restaurant */
                  <div
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: isAdmin ? 'flex-end' : 'flex-start',
                    }}
                  >
                    <div
                      style={{
                        maxWidth: '80%',
                        padding: '10px 14px',
                        borderRadius: isAdmin ? '14px 14px 4px 14px' : '14px 14px 14px 4px',
                        background: isAdmin
                          ? 'color-mix(in oklab, var(--accent) 12%, var(--paper))'
                          : 'var(--line-2)',
                        border: isAdmin
                          ? '.5px solid color-mix(in oklab, var(--accent) 25%, var(--line))'
                          : '.5px solid var(--line)',
                      }}
                    >
                      <p style={{ fontSize: 13.5, color: 'var(--ink)', lineHeight: 1.55, whiteSpace: 'pre-wrap' }}>
                        {m.body}
                      </p>
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 5,
                        marginTop: 4,
                        flexDirection: isAdmin ? 'row-reverse' : 'row',
                      }}
                    >
                      <span style={{ fontSize: 11, color: 'var(--ink-3)' }}>{m.author_name}</span>
                      <BubbleTime ts={m.created_at} locale={locale} />
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {/* Reply box */}
        <div
          style={{
            borderTop: '.5px solid var(--line)',
            padding: '14px 18px',
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
          }}
        >
          <textarea
            value={reply}
            onChange={(e) => setReply(e.target.value)}
            rows={3}
            placeholder={tAdmin('replyPlaceholder')}
            style={{
              width: '100%',
              resize: 'none',
              fontSize: 13.5,
              color: 'var(--ink)',
              background: 'var(--bg)',
              border: '.5px solid var(--line)',
              borderRadius: 10,
              padding: '10px 14px',
              outline: 'none',
              lineHeight: 1.55,
              fontFamily: 'inherit',
            }}
            onFocus={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--accent)' }}
            onBlur={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--line)' }}
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && reply.trim()) {
                replyMutation.mutate({ body: reply, is_internal: isInternal })
              }
            }}
          />

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
            <label
              style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12.5, color: 'var(--ink-3)', cursor: 'pointer' }}
            >
              <input
                type="checkbox"
                checked={isInternal}
                onChange={(e) => setIsInternal(e.target.checked)}
                style={{ width: 14, height: 14, accentColor: 'var(--amber)', cursor: 'pointer' }}
              />
              <Lock className="h-3 w-3" style={{ color: 'var(--amber)' }} />
              {tAdmin('internalNote')}
            </label>

            <button
              onClick={() => replyMutation.mutate({ body: reply, is_internal: isInternal })}
              disabled={!reply.trim() || replyMutation.isPending}
              style={{
                display: 'flex', alignItems: 'center', gap: 6,
                padding: '8px 16px', borderRadius: 9,
                fontSize: 13, fontWeight: 600,
                background: isInternal ? 'color-mix(in oklab, var(--amber) 90%, transparent)' : 'var(--accent)',
                color: '#fff',
                border: 'none',
                cursor: !reply.trim() || replyMutation.isPending ? 'not-allowed' : 'pointer',
                opacity: !reply.trim() || replyMutation.isPending ? .55 : 1,
                boxShadow: '0 1px 0 rgba(255,255,255,.18) inset',
              }}
            >
              {replyMutation.isPending ? (
                <span
                  className="h-3.5 w-3.5 rounded-full border-2 border-white/40 border-t-white"
                  style={{ animation: 'spin .7s linear infinite' }}
                />
              ) : (
                <Send className="h-3.5 w-3.5" />
              )}
              {replyMutation.isPending ? tAdmin('sending') : tAdmin('send')}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
