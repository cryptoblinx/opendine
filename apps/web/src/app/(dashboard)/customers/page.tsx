'use client'

import { Fragment, useMemo, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import { api } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import type { Reservation, Restaurant } from '@opendine/types'

// ─── Types ────────────────────────────────────────────────────────────────────

interface CustomerRecord {
  userId: string
  full_name: string
  email: string
  phone?: string
  total: number
  completed: number
  cancelled: number
  upcoming: number
  lastVisit: string | null
  nextVisit: string | null
  firstSeen: string
}

interface GuestProfile {
  id: string
  restaurant_id: string
  user_id: string
  full_name: string
  email: string
  phone: string | null
  total_reservations: number
  completed_visits: number
  no_show_count: number
  cancelled_count: number
  total_covers: number
  first_visit_date: string | null
  last_visit_date: string | null
  is_vip: boolean
  tags: string[] | null
  internal_notes: string | null
  avg_party_size: number | null
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const STATUS_ACTIVE = new Set(['confirmed', 'pending'])
const TODAY = new Date().toISOString().slice(0, 10)

function buildCustomers(reservations: Reservation[]): CustomerRecord[] {
  const map = new Map<string, CustomerRecord>()
  for (const r of reservations) {
    if (!r.user) continue
    const uid = r.user.id
    if (!map.has(uid)) {
      map.set(uid, {
        userId: uid,
        full_name: r.user.full_name,
        email: r.user.email,
        phone: r.user.phone ?? undefined,
        total: 0,
        completed: 0,
        cancelled: 0,
        upcoming: 0,
        lastVisit: null,
        nextVisit: null,
        firstSeen: r.reservation_date,
      })
    }
    const rec = map.get(uid)!
    rec.total += 1
    if (r.status === 'completed') rec.completed += 1
    if (r.status === 'cancelled') rec.cancelled += 1
    if (STATUS_ACTIVE.has(r.status) && r.reservation_date >= TODAY) rec.upcoming += 1
    if (r.reservation_date < TODAY && !STATUS_ACTIVE.has(r.status)) {
      if (!rec.lastVisit || r.reservation_date > rec.lastVisit) rec.lastVisit = r.reservation_date
    }
    if (r.reservation_date >= TODAY && STATUS_ACTIVE.has(r.status)) {
      if (!rec.nextVisit || r.reservation_date < rec.nextVisit) rec.nextVisit = r.reservation_date
    }
    if (r.reservation_date < rec.firstSeen) rec.firstSeen = r.reservation_date
  }
  return Array.from(map.values()).sort((a, b) => b.total - a.total)
}

function formatDate(d: string | null, locale: string): string {
  if (!d) return '—'
  return new Date(d + 'T12:00:00').toLocaleDateString(locale, {
    day: 'numeric', month: 'short', year: 'numeric',
  })
}

// ─── Status Badge ─────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: string }) {
  const tStatus = useTranslations('status')
  const configs: Record<string, { label: string; className: string }> = {
    confirmed: { label: tStatus('confirmed'), className: 'bg-green-100 text-green-800' },
    pending:   { label: tStatus('pending'),   className: 'bg-yellow-100 text-yellow-800' },
    completed: { label: tStatus('completed'), className: 'bg-blue-100 text-blue-800' },
    cancelled: { label: tStatus('cancelled'), className: 'bg-red-100 text-red-800' },
    no_show:   { label: tStatus('no_show'),   className: 'bg-stone-100 text-stone-600' },
  }
  const cfg = configs[status] ?? { label: status, className: 'bg-stone-100 text-stone-600' }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium ${cfg.className}`}>
      {cfg.label}
    </span>
  )
}

// ─── Component ────────────────────────────────────────────────────────────────

export default function CustomersPage() {
  const t = useTranslations('customers')
  const tCommon = useTranslations('common')
  const locale = useLocale()

  const [activeTab, setActiveTab] = useState<'crm' | 'history'>('crm')
  const [search, setSearch] = useState('')
  const [vipOnly, setVipOnly] = useState(false)
  const [expanded, setExpanded] = useState<string | null>(null)
  const [editingProfile, setEditingProfile] = useState<string | null>(null)
  const [editNotes, setEditNotes] = useState('')
  const [editTags, setEditTags] = useState('')

  const qc = useQueryClient()

  // 1. Get my restaurant
  const { data: restaurants } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
  })
  const restaurant = restaurants?.[0]

  // 2. CRM tab — API-backed guest profiles
  const { data: guestData, isLoading: crmLoading } = useQuery<{ items: GuestProfile[]; total: number }>({
    queryKey: ['guest-profiles', restaurant?.id, search, vipOnly],
    queryFn: () =>
      api.get(`/restaurants/${restaurant!.id}/guests`, {
        params: {
          search: search || undefined,
          vip_only: vipOnly || undefined,
          size: 200,
        },
      }).then(r => r.data),
    enabled: !!restaurant?.id && activeTab === 'crm',
  })
  const guestProfiles = guestData?.items ?? []

  // 3. History tab — reservation-derived
  const { data: reservations = [], isLoading: historyLoading } = useQuery<Reservation[]>({
    queryKey: ['restaurant-reservations-all', restaurant?.id],
    queryFn: async () => {
      const size = 200
      let page = 1
      let pages = 1
      const all: Reservation[] = []
      while (page <= pages) {
        const res = await api.get(`/reservations/restaurant/${restaurant!.id}`, { params: { size, page } })
        all.push(...res.data.items)
        pages = res.data.pages
        page += 1
      }
      return all
    },
    enabled: !!restaurant?.id && activeTab === 'history',
  })
  const customers = useMemo(() => buildCustomers(reservations), [reservations])
  const filteredCustomers = useMemo(() => {
    if (!search.trim()) return customers
    const q = search.toLowerCase()
    return customers.filter(c =>
      c.full_name.toLowerCase().includes(q) ||
      c.email.toLowerCase().includes(q) ||
      (c.phone ?? '').includes(q)
    )
  }, [customers, search])
  const expandedReservations = useMemo(() => {
    if (!expanded) return []
    return reservations
      .filter(r => r.user?.id === expanded)
      .sort((a, b) => b.reservation_date.localeCompare(a.reservation_date))
  }, [expanded, reservations])

  // 4. Patch mutation
  const patchGuest = useMutation({
    mutationFn: ({ profileId, data }: { profileId: string; data: object }) =>
      api.patch(`/restaurants/${restaurant!.id}/guests/${profileId}`, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['guest-profiles', restaurant?.id] })
      setEditingProfile(null)
    },
  })

  const startEdit = (p: GuestProfile) => {
    setEditingProfile(p.id)
    setEditNotes(p.internal_notes ?? '')
    setEditTags((p.tags ?? []).join(', '))
  }

  const saveEdit = (profileId: string) => {
    const tags = editTags
      .split(',')
      .map(tg => tg.trim())
      .filter(Boolean)
    patchGuest.mutate({ profileId, data: { internal_notes: editNotes, tags } })
  }

  const toggleVip = (p: GuestProfile) => {
    patchGuest.mutate({ profileId: p.id, data: { is_vip: !p.is_vip } })
  }

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </div>

      {!restaurant && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      )}

      {/* Tab bar */}
      <div className="flex gap-2 border-b">
        {(['crm', 'history'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => { setActiveTab(tab); setExpanded(null) }}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors ${
              activeTab === tab
                ? 'border-orange-500 text-orange-600'
                : 'border-transparent text-muted-foreground hover:text-foreground'
            }`}
          >
            {tab === 'crm' ? t('crmTab') : t('historyTab')}
          </button>
        ))}
      </div>

      {/* ── CRM Tab ── */}
      {activeTab === 'crm' && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <CardTitle>{t('profilesTitle')}</CardTitle>
                <CardDescription className="mt-1">
                  {t('profileCount', { count: guestProfiles.length })}
                  {vipOnly && ` · ${t('vipOnly')}`}
                </CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <Input
                  placeholder={t('searchPlaceholder')}
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  className="max-w-xs"
                />
                <Button
                  variant={vipOnly ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => setVipOnly(v => !v)}
                >
                  ★ VIP
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {crmLoading ? (
              <div className="py-16 text-center text-muted-foreground text-sm">{t('loading')}</div>
            ) : guestProfiles.length === 0 ? (
              <div className="py-16 text-center text-muted-foreground text-sm">
                {search || vipOnly ? t('noFoundProfiles') : t('noProfiles')}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b bg-stone-50/60 text-xs text-muted-foreground uppercase tracking-wide">
                      <th className="px-4 py-3 text-start font-medium">{t('colCustomer')}</th>
                      <th className="px-4 py-3 text-end font-medium">{t('colVisits')}</th>
                      <th className="px-4 py-3 text-end font-medium">{t('colNoShow')}</th>
                      <th className="px-4 py-3 text-end font-medium">{t('colAvgParty')}</th>
                      <th className="px-4 py-3 text-end font-medium">{t('colLastVisit')}</th>
                      <th className="px-4 py-3 text-start font-medium">{t('colTags')}</th>
                      <th className="px-4 py-3 text-center font-medium">{t('colVIP')}</th>
                      <th className="px-4 py-3" />
                    </tr>
                  </thead>
                  <tbody>
                    {guestProfiles.map(p => (
                      <Fragment key={p.id}>
                        <tr className="border-b hover:bg-stone-50 transition-colors">
                          <td className="px-4 py-3">
                            <div className="font-medium text-stone-900 flex items-center gap-2">
                              {p.full_name}
                              {p.is_vip && (
                                <span className="text-amber-500 text-xs font-bold">★ VIP</span>
                              )}
                            </div>
                            <div className="text-xs text-muted-foreground">{p.email}</div>
                            {p.phone && <div className="text-xs text-muted-foreground">{p.phone}</div>}
                          </td>
                          <td className="px-4 py-3 text-end font-semibold">{p.completed_visits}</td>
                          <td className="px-4 py-3 text-end text-muted-foreground">{p.no_show_count}</td>
                          <td className="px-4 py-3 text-end text-muted-foreground">
                            {p.avg_party_size ?? '—'}
                          </td>
                          <td className="px-4 py-3 text-end text-muted-foreground">
                            {formatDate(p.last_visit_date, locale)}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-1">
                              {(p.tags ?? []).map(tag => (
                                <Badge key={tag} variant="outline" className="text-[10px] py-0">
                                  {tag}
                                </Badge>
                              ))}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-center">
                            <button
                              onClick={() => toggleVip(p)}
                              className={`text-lg leading-none ${p.is_vip ? 'text-amber-400' : 'text-stone-300 hover:text-amber-300'}`}
                              title={p.is_vip ? t('removeVip') : t('markVip')}
                            >
                              ★
                            </button>
                          </td>
                          <td className="px-4 py-3">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() =>
                                editingProfile === p.id ? setEditingProfile(null) : startEdit(p)
                              }
                            >
                              {editingProfile === p.id ? t('close') : tCommon('edit')}
                            </Button>
                          </td>
                        </tr>

                        {/* Inline edit panel */}
                        {editingProfile === p.id && (
                          <tr className="bg-orange-50/40">
                            <td colSpan={8} className="px-4 py-4">
                              <div className="space-y-3 max-w-lg">
                                <div>
                                  <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider block mb-1">
                                    {t('internalNotes')}
                                  </label>
                                  <Textarea
                                    value={editNotes}
                                    onChange={e => setEditNotes(e.target.value)}
                                    rows={3}
                                    placeholder={t('notesPlaceholder')}
                                  />
                                </div>
                                <div>
                                  <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider block mb-1">
                                    {t('tagsLabel')}
                                  </label>
                                  <Input
                                    value={editTags}
                                    onChange={e => setEditTags(e.target.value)}
                                    placeholder={t('tagsPlaceholder')}
                                  />
                                </div>
                                <div className="flex gap-2">
                                  <Button
                                    size="sm"
                                    onClick={() => saveEdit(p.id)}
                                    disabled={patchGuest.isPending}
                                  >
                                    {tCommon('save')}
                                  </Button>
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setEditingProfile(null)}
                                  >
                                    {tCommon('cancel')}
                                  </Button>
                                </div>
                              </div>
                              {p.internal_notes && editingProfile !== p.id && (
                                <p className="text-xs text-muted-foreground mt-2 italic">
                                  {p.internal_notes}
                                </p>
                              )}
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* ── History Tab ── */}
      {activeTab === 'history' && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <Card>
              <CardContent className="pt-5">
                <p className="text-xs text-muted-foreground uppercase tracking-wider">{t('uniqueCustomers')}</p>
                <p className="text-3xl font-bold mt-1">{customers.length}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-5">
                <p className="text-xs text-muted-foreground uppercase tracking-wider">{t('totalVisits')}</p>
                <p className="text-3xl font-bold mt-1">{reservations.length}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-5">
                <p className="text-xs text-muted-foreground uppercase tracking-wider">{t('returningCustomers')}</p>
                <p className="text-3xl font-bold mt-1">{customers.filter(c => c.total > 1).length}</p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-4">
                <div>
                  <CardTitle>{t('historyTitle')}</CardTitle>
                  <CardDescription className="mt-1">
                    {t('customerCount', { count: filteredCustomers.length })}
                  </CardDescription>
                </div>
                <Input
                  placeholder={t('searchPlaceholder')}
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  className="max-w-xs"
                />
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {historyLoading ? (
                <div className="py-16 text-center text-muted-foreground text-sm">{t('loadingHistory')}</div>
              ) : filteredCustomers.length === 0 ? (
                <div className="py-16 text-center text-muted-foreground text-sm">
                  {search ? t('noFoundCustomers') : t('noCustomers')}
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b bg-stone-50/60 text-xs text-muted-foreground uppercase tracking-wide">
                        <th className="px-4 py-3 text-start font-medium">{t('colCustomer')}</th>
                        <th className="px-4 py-3 text-end font-medium">{t('colVisits')}</th>
                        <th className="px-4 py-3 text-end font-medium">{t('colCompleted')}</th>
                        <th className="px-4 py-3 text-end font-medium">{t('colNext')}</th>
                        <th className="px-4 py-3 text-end font-medium">{t('colLastVisit')}</th>
                        <th className="px-4 py-3 text-end font-medium">{t('since')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredCustomers.map(c => (
                        <Fragment key={c.userId}>
                          <tr
                            onClick={() => setExpanded(expanded === c.userId ? null : c.userId)}
                            className="border-b hover:bg-stone-50 cursor-pointer transition-colors"
                          >
                            <td className="px-4 py-3">
                              <div className="font-medium text-stone-900">{c.full_name}</div>
                              <div className="text-xs text-muted-foreground">{c.email}</div>
                              {c.phone && <div className="text-xs text-muted-foreground">{c.phone}</div>}
                            </td>
                            <td className="px-4 py-3 text-end">
                              <span className="font-semibold">{c.total}</span>
                              {c.total > 1 && (
                                <Badge variant="secondary" className="ms-2 text-[10px] py-0">
                                  {t('returning')}
                                </Badge>
                              )}
                            </td>
                            <td className="px-4 py-3 text-end text-muted-foreground">{c.completed}</td>
                            <td className="px-4 py-3 text-end">
                              {c.upcoming > 0 ? (
                                <span className="text-orange-600 font-medium">{formatDate(c.nextVisit, locale)}</span>
                              ) : (
                                <span className="text-muted-foreground">—</span>
                              )}
                            </td>
                            <td className="px-4 py-3 text-end text-muted-foreground">
                              {formatDate(c.lastVisit, locale)}
                            </td>
                            <td className="px-4 py-3 text-end text-muted-foreground text-xs">
                              {formatDate(c.firstSeen, locale)}
                            </td>
                          </tr>
                          {expanded === c.userId && (
                            <tr className="bg-stone-50/80">
                              <td colSpan={6} className="px-4 py-3">
                                <div className="space-y-2">
                                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2">
                                    {t('allReservationsOf', { name: c.full_name })}
                                  </p>
                                  {expandedReservations.map(r => (
                                    <div
                                      key={r.id}
                                      className="flex items-center gap-4 rounded-lg bg-white border border-stone-100 px-3 py-2 text-sm"
                                    >
                                      <span className="font-medium text-stone-700 w-28 flex-shrink-0">
                                        {formatDate(r.reservation_date, locale)}
                                      </span>
                                      <span className="text-muted-foreground w-14 flex-shrink-0">
                                        {r.reservation_start}
                                      </span>
                                      <span className="text-muted-foreground text-xs">
                                        {r.party_size} {t('persAbbr')}
                                      </span>
                                      <StatusBadge status={r.status} />
                                      {r.notes && (
                                        <span className="text-xs text-stone-400 truncate max-w-xs">
                                          💬 {r.notes}
                                        </span>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  )
}
