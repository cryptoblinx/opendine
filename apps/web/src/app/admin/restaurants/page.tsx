'use client'

import { Fragment, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useLocale, useTranslations } from 'next-intl'
import { appLocale } from '@/i18n/locales'
import { api, getErrorMessage } from '@/lib/api'
import { statusColor, statusLabel } from '@/lib/utils'
import type { Restaurant } from '@opendine/types'
import { toast } from '@/hooks/use-toast'
import { ExternalLink, CheckCircle2, XCircle, PauseCircle, X } from 'lucide-react'
import { bookingUrl } from '@/lib/siteUrl'

type FilterTab = 'pending' | 'all' | 'approved' | 'rejected' | 'suspended'
type ConfirmAction = 'approve' | 'reject' | 'suspend'

/* ── Confirm modal ─────────────────────────────────────────────────────── */
function ConfirmModal({
  restaurant,
  action,
  onConfirm,
  onCancel,
  loading,
}: {
  restaurant: Restaurant
  action: ConfirmAction
  onConfirm: () => void
  onCancel: () => void
  loading: boolean
}) {
  const tAdmin = useTranslations('admin')
  const tCommon = useTranslations('common')

  const ACTION_META: Record<ConfirmAction, { label: string; description: string; color: string }> = {
    approve: { label: tAdmin('confirmApproveLabel'), description: tAdmin('confirmApproveDesc'), color: 'var(--green)' },
    reject:  { label: tAdmin('confirmRejectLabel'),  description: tAdmin('confirmRejectDesc'),  color: 'var(--red)'   },
    suspend: { label: tAdmin('confirmSuspendLabel'), description: tAdmin('confirmSuspendDesc'), color: 'var(--amber)' },
  }

  const meta = ACTION_META[action]

  return (
    <div
      style={{
        position: 'fixed', inset: 0, zIndex: 999,
        background: 'rgba(20,17,15,.55)',
        backdropFilter: 'blur(4px)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: 24,
      }}
      onClick={onCancel}
    >
      <div
        style={{
          background: 'var(--paper)',
          border: '.5px solid var(--line)',
          borderRadius: 16,
          padding: 28,
          width: '100%',
          maxWidth: 420,
          animation: 'scale-in .22s cubic-bezier(.2,.8,.2,1)',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 16 }}>
          <div>
            <p style={{ fontSize: 15, fontWeight: 600, color: 'var(--ink)', marginBottom: 4 }}>
              {meta.label}
            </p>
            <p style={{ fontSize: 12.5, color: 'var(--ink-3)', lineHeight: 1.5 }}>
              {meta.description}
            </p>
          </div>
          <button
            onClick={onCancel}
            style={{ color: 'var(--ink-3)', cursor: 'pointer', padding: 4, flexShrink: 0 }}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div
          style={{
            background: 'var(--line-2)',
            borderRadius: 10,
            padding: '10px 14px',
            marginBottom: 20,
          }}
        >
          <p style={{ fontSize: 14, fontWeight: 600, color: 'var(--ink)' }}>{restaurant.name}</p>
          <p style={{ fontSize: 12, color: 'var(--ink-3)', fontFamily: 'var(--font-mono)', marginTop: 2 }}>
            {restaurant.slug}
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          <button
            onClick={onCancel}
            style={{
              flex: 1, padding: '9px 16px', borderRadius: 10, fontSize: 13.5, fontWeight: 500,
              border: '.5px solid var(--line)', background: 'transparent', color: 'var(--ink-2)',
              cursor: 'pointer',
            }}
          >
            {tCommon('cancel')}
          </button>
          <button
            onClick={onConfirm}
            disabled={loading}
            style={{
              flex: 1, padding: '9px 16px', borderRadius: 10, fontSize: 13.5, fontWeight: 600,
              border: 'none', background: meta.color, color: '#fff',
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? .6 : 1,
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
            }}
          >
            {loading && (
              <span
                className="h-3.5 w-3.5 rounded-full border-2 border-white/40 border-t-white flex-shrink-0"
                style={{ animation: 'spin .7s linear infinite' }}
              />
            )}
            {tCommon('confirm')}
          </button>
        </div>
      </div>
    </div>
  )
}

/* ── Page ──────────────────────────────────────────────────────────────── */
export default function AdminRestaurantsPage() {
  const qc = useQueryClient()
  const tAdmin = useTranslations('admin')
  const locale = appLocale(useLocale())
  const [filter, setFilter] = useState<FilterTab>('pending')
  const [confirm, setConfirm] = useState<{ restaurant: Restaurant; action: ConfirmAction } | null>(null)

  const FILTER_TABS: { key: FilterTab; label: string }[] = [
    { key: 'pending',   label: tAdmin('tabPending')   },
    { key: 'all',       label: tAdmin('tabAll')        },
    { key: 'approved',  label: tAdmin('tabApproved')   },
    { key: 'rejected',  label: tAdmin('tabRejected')   },
    { key: 'suspended', label: tAdmin('tabSuspended')  },
  ]

  const { data: restaurantsData, isLoading } = useQuery({
    queryKey: ['admin-restaurants', filter],
    queryFn: () =>
      api.get('/admin/restaurants', {
        params: { ...(filter !== 'all' ? { approval_status: filter } : {}), size: 100 },
      }).then((r) => r.data),
  })

  const restaurants: Restaurant[] = restaurantsData?.items ?? []

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['admin-restaurants'] })
    qc.invalidateQueries({ queryKey: ['admin-metrics'] })
  }

  const approveMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/admin/restaurants/${id}/approve`),
    onSuccess: () => { invalidate(); toast({ title: tAdmin('restaurantApproved') }); setConfirm(null) },
    onError:   (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const rejectMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/admin/restaurants/${id}/reject`),
    onSuccess: () => { invalidate(); toast({ title: tAdmin('restaurantRejected') }); setConfirm(null) },
    onError:   (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const suspendMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/admin/restaurants/${id}/suspend`),
    onSuccess: () => { invalidate(); toast({ title: tAdmin('restaurantSuspended') }); setConfirm(null) },
    onError:   (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const isPending = approveMutation.isPending || rejectMutation.isPending || suspendMutation.isPending

  function handleConfirm() {
    if (!confirm) return
    const { restaurant, action } = confirm
    if (action === 'approve') approveMutation.mutate(restaurant.id)
    else if (action === 'reject') rejectMutation.mutate(restaurant.id)
    else suspendMutation.mutate(restaurant.id)
  }

  return (
    <>
      {confirm && (
        <ConfirmModal
          restaurant={confirm.restaurant}
          action={confirm.action}
          onConfirm={handleConfirm}
          onCancel={() => setConfirm(null)}
          loading={isPending}
        />
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
        <div>
          <h1
            className="font-serif"
            style={{ fontSize: 26, fontWeight: 500, letterSpacing: '-.025em', color: 'var(--ink)', lineHeight: 1.05, marginBottom: 4 }}
          >
            {tAdmin('restaurantsTitle')}
          </h1>
          <p style={{ fontSize: 13.5, color: 'var(--ink-3)' }}>
            {tAdmin('restaurantsSubtitle')}
          </p>
        </div>

        <div
          style={{
            background: 'var(--paper)',
            border: '.5px solid var(--line)',
            borderRadius: 14,
            overflow: 'hidden',
          }}
        >
          {/* Card header */}
          <div
            style={{
              padding: '16px 20px',
              borderBottom: '.5px solid var(--line)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: 12,
            }}
          >
            <p style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink)' }}>
              {tAdmin('restaurantCount', { count: restaurantsData?.total ?? 0 })}
            </p>
            {/* Filter pills */}
            <div
              style={{
                display: 'flex', gap: 2,
                background: 'var(--line-2)',
                borderRadius: 10, padding: 3,
              }}
            >
              {FILTER_TABS.map(({ key, label }) => (
                <button
                  key={key}
                  onClick={() => setFilter(key)}
                  style={{
                    padding: '5px 11px', borderRadius: 8,
                    fontSize: 12, fontWeight: 500,
                    cursor: 'pointer',
                    background: filter === key ? 'var(--paper)' : 'transparent',
                    color: filter === key ? 'var(--ink)' : 'var(--ink-3)',
                    border: filter === key ? '.5px solid var(--line)' : 'none',
                    boxShadow: filter === key ? '0 1px 3px rgba(0,0,0,.06)' : 'none',
                    transition: 'all 160ms',
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Table body */}
          <div style={{ padding: '0 20px' }}>
            {isLoading ? (
              <p style={{ padding: '32px 0', textAlign: 'center', fontSize: 13, color: 'var(--ink-3)' }}>
                {tAdmin('loading')}
              </p>
            ) : restaurants.length === 0 ? (
              <p style={{ padding: '32px 0', textAlign: 'center', fontSize: 13, color: 'var(--ink-3)' }}>
                {tAdmin('noRestaurantsFilter')}
              </p>
            ) : (
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', fontSize: 13, borderCollapse: 'collapse' }}>
                  <thead>
                    <tr style={{ borderBottom: '.5px solid var(--line)' }}>
                      {[tAdmin('colName'), tAdmin('colCity'), tAdmin('colType'), tAdmin('colSlug'), tAdmin('colStatus'), ''].map((h) => (
                        <th
                          key={h}
                          style={{
                            padding: '12px 12px 12px 0',
                            textAlign: h === '' ? 'right' : 'left',
                            fontSize: 11,
                            fontWeight: 600,
                            textTransform: 'uppercase',
                            letterSpacing: '.08em',
                            color: 'var(--ink-3)',
                            fontFamily: 'var(--font-mono)',
                            whiteSpace: 'nowrap',
                          }}
                        >
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {restaurants.map((r) => (
                      <Fragment key={r.id}>
                      <tr
                        style={{ borderBottom: '.5px solid var(--line-2)' }}
                        onMouseEnter={e => (e.currentTarget as HTMLElement).style.background = 'var(--line-2)'}
                        onMouseLeave={e => (e.currentTarget as HTMLElement).style.background = ''}
                      >
                        <td style={{ padding: '12px 12px 12px 0', fontWeight: 500, color: 'var(--ink)' }}>
                          {r.name}
                        </td>
                        <td style={{ padding: '12px 12px 12px 0', color: 'var(--ink-3)' }}>
                          {r.city}
                        </td>
                        <td style={{ padding: '12px 12px 12px 0', color: 'var(--ink-3)', textTransform: 'capitalize' }}>
                          {r.cuisine_type}
                        </td>
                        <td style={{ padding: '12px 12px 12px 0' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11.5, color: 'var(--ink-3)' }}>
                              {r.slug}
                            </span>
                            <a
                              href={bookingUrl(r.slug)}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{ color: 'var(--ink-3)' }}
                            >
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          </div>
                        </td>
                        <td style={{ padding: '12px 12px 12px 0' }}>
                          <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${statusColor(r.approval_status)}`}>
                            {statusLabel(r.approval_status, locale)}
                          </span>
                        </td>
                        <td style={{ padding: '12px 0', textAlign: 'end' }}>
                          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 6 }}>
                            {r.approval_status !== 'approved' && (
                              <button
                                onClick={() => setConfirm({ restaurant: r, action: 'approve' })}
                                disabled={isPending}
                                style={{
                                  display: 'flex', alignItems: 'center', gap: 4,
                                  padding: '4px 10px', borderRadius: 7, fontSize: 12, fontWeight: 500,
                                  border: '.5px solid color-mix(in oklab, var(--green) 40%, var(--line))',
                                  background: 'color-mix(in oklab, var(--green) 8%, transparent)',
                                  color: 'var(--green)', cursor: 'pointer',
                                  opacity: isPending ? .5 : 1,
                                }}
                              >
                                <CheckCircle2 className="h-3 w-3" />
                                {tAdmin('approve')}
                              </button>
                            )}
                            {r.approval_status !== 'rejected' && (
                              <button
                                onClick={() => setConfirm({ restaurant: r, action: 'reject' })}
                                disabled={isPending}
                                style={{
                                  display: 'flex', alignItems: 'center', gap: 4,
                                  padding: '4px 10px', borderRadius: 7, fontSize: 12, fontWeight: 500,
                                  border: '.5px solid color-mix(in oklab, var(--red) 40%, var(--line))',
                                  background: 'color-mix(in oklab, var(--red) 8%, transparent)',
                                  color: 'var(--red)', cursor: 'pointer',
                                  opacity: isPending ? .5 : 1,
                                }}
                              >
                                <XCircle className="h-3 w-3" />
                                {tAdmin('reject')}
                              </button>
                            )}
                            {r.approval_status === 'approved' && (
                              <button
                                onClick={() => setConfirm({ restaurant: r, action: 'suspend' })}
                                disabled={isPending}
                                style={{
                                  display: 'flex', alignItems: 'center', gap: 4,
                                  padding: '4px 10px', borderRadius: 7, fontSize: 12, fontWeight: 500,
                                  border: '.5px solid color-mix(in oklab, var(--amber) 40%, var(--line))',
                                  background: 'color-mix(in oklab, var(--amber) 8%, transparent)',
                                  color: 'var(--amber)', cursor: 'pointer',
                                  opacity: isPending ? .5 : 1,
                                }}
                              >
                                <PauseCircle className="h-3 w-3" />
                                {tAdmin('suspend')}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  )
}
