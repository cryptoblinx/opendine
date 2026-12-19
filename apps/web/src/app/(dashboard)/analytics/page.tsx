'use client'

import { useState, useMemo, useEffect, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslations, useLocale } from 'next-intl'
import { api } from '@/lib/api'
import { fetchAllReservations } from '@/lib/fetchAllReservations'
import { useAuthStore } from '@/store/auth'
import type { Reservation } from '@opendine/types'
import {
  CalendarCheck,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Users,
  TrendingUp,
} from 'lucide-react'
import { startOfWeek, startOfMonth, parseISO, isAfter, isBefore, addDays, format } from 'date-fns'

type Frame = 'today' | 'week' | 'month' | 'all'

interface FrameConfig {
  label: string
  filter: (r: Reservation) => boolean
}

function pct(n: number, total: number) {
  return total > 0 ? Math.round((n / total) * 100) : 0
}

/* ── Count-up hook ─────────────────────────────────────────────────────── */
function useCountUp(target: number, duration = 600) {
  const [display, setDisplay] = useState(0)
  const raf = useRef<number>(0)

  useEffect(() => {
    if (target === 0) { setDisplay(0); return }
    const start = performance.now()
    const from = 0
    const animate = (now: number) => {
      const tVal = Math.min((now - start) / duration, 1)
      const ease = 1 - Math.pow(1 - tVal, 3)
      setDisplay(Math.round(from + (target - from) * ease))
      if (tVal < 1) raf.current = requestAnimationFrame(animate)
    }
    raf.current = requestAnimationFrame(animate)
    return () => cancelAnimationFrame(raf.current)
  }, [target, duration])

  return display
}

/* ── Shimmer skeleton ──────────────────────────────────────────────────── */
function Shimmer({ w, h, radius = 6 }: { w: string | number; h: number; radius?: number }) {
  return (
    <div
      style={{
        width: w,
        height: h,
        borderRadius: radius,
        background: 'linear-gradient(90deg, var(--line-2) 25%, color-mix(in oklab, var(--line) 60%, transparent) 50%, var(--line-2) 75%)',
        backgroundSize: '200% 100%',
        animation: 'shimmer 1.4s infinite',
      }}
    />
  )
}

/* ── Stat card ─────────────────────────────────────────────────────────── */
function StatCard({
  title,
  value,
  sub,
  icon: Icon,
  accent = false,
  loading,
}: {
  title: string
  value: number | string
  sub?: string
  icon: React.ComponentType<{ className?: string; style?: React.CSSProperties }>
  accent?: boolean
  loading?: boolean
}) {
  const numericValue = typeof value === 'number' ? value : 0
  const animated = useCountUp(loading ? 0 : numericValue)

  return (
    <div
      style={{
        background: 'var(--paper)',
        border: '.5px solid var(--line)',
        borderRadius: 14,
        padding: '18px 20px',
        display: 'flex',
        alignItems: 'flex-start',
        justifyContent: 'space-between',
        gap: 12,
      }}
    >
      <div style={{ minWidth: 0 }}>
        <p
          style={{
            fontSize: 10.5,
            fontWeight: 600,
            textTransform: 'uppercase',
            letterSpacing: '.1em',
            color: 'var(--ink-3)',
            fontFamily: 'var(--font-mono)',
            marginBottom: 6,
          }}
        >
          {title}
        </p>
        {loading ? (
          <Shimmer w={56} h={28} />
        ) : (
          <p
            style={{
              fontSize: 28,
              fontWeight: 700,
              letterSpacing: '-.03em',
              color: accent ? 'var(--accent)' : 'var(--ink)',
              lineHeight: 1,
              fontFamily: 'var(--font-serif)',
            }}
          >
            {typeof value === 'number' ? animated : value}
          </p>
        )}
        {sub && !loading && (
          <p style={{ fontSize: 12, color: 'var(--ink-3)', marginTop: 4 }}>{sub}</p>
        )}
      </div>
      <div
        style={{
          width: 36,
          height: 36,
          borderRadius: 10,
          flexShrink: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          background: accent
            ? 'color-mix(in oklab, var(--accent) 12%, transparent)'
            : 'var(--line-2)',
        }}
      >
        <Icon
          className="h-4 w-4"
          style={{ color: accent ? 'var(--accent)' : 'var(--ink-3)' }}
        />
      </div>
    </div>
  )
}

/* ── Bar row ───────────────────────────────────────────────────────────── */
const BAR_COLORS: Record<string, string> = {
  confirmed: 'var(--accent-3)',
  completed: 'var(--blue)',
  pending:   'var(--amber)',
  cancelled: 'var(--red)',
  no_show:   'var(--ink-3)',
}

function BarRow({
  label,
  count,
  total,
  colorKey,
  delay = 0,
}: {
  label: string
  count: number
  total: number
  colorKey: string
  delay?: number
}) {
  const pctVal = pct(count, total)
  const [animated, setAnimated] = useState(0)

  useEffect(() => {
    const timer = setTimeout(() => setAnimated(pctVal), delay)
    return () => clearTimeout(timer)
  }, [pctVal, delay])

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 6 }}>
        <span style={{ fontSize: 13, color: 'var(--ink-2)' }}>{label}</span>
        <span style={{ fontSize: 12, fontFamily: 'var(--font-mono)', color: 'var(--ink-3)' }}>
          {count} <span style={{ opacity: .55 }}>({pctVal}%)</span>
        </span>
      </div>
      <div
        style={{
          height: 6,
          width: '100%',
          borderRadius: 99,
          background: 'var(--line-2)',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${animated}%`,
            borderRadius: 99,
            background: BAR_COLORS[colorKey] ?? 'var(--accent)',
            transition: 'width .6s cubic-bezier(.2,.8,.2,1)',
          }}
        />
      </div>
    </div>
  )
}

/* ── KPI pill ──────────────────────────────────────────────────────────── */
function KpiPill({
  label,
  value,
  sub,
  warn,
}: {
  label: string
  value: string
  sub: string
  warn?: boolean
}) {
  return (
    <div
      style={{
        background: 'var(--paper)',
        border: '.5px solid var(--line)',
        borderRadius: 14,
        padding: '18px 20px',
      }}
    >
      <p
        style={{
          fontSize: 10.5,
          fontWeight: 600,
          textTransform: 'uppercase',
          letterSpacing: '.1em',
          color: 'var(--ink-3)',
          fontFamily: 'var(--font-mono)',
          marginBottom: 6,
        }}
      >
        {label}
      </p>
      <p
        style={{
          fontSize: 28,
          fontWeight: 700,
          letterSpacing: '-.03em',
          color: warn ? 'var(--red)' : 'var(--accent-3)',
          lineHeight: 1,
          fontFamily: 'var(--font-serif)',
        }}
      >
        {value}
      </p>
      <p style={{ fontSize: 12, color: 'var(--ink-3)', marginTop: 4 }}>{sub}</p>
    </div>
  )
}

/* ── Page ──────────────────────────────────────────────────────────────── */
export default function AnalyticsPage() {
  const { user } = useAuthStore()
  const t = useTranslations('analytics')
  const locale = useLocale()
  const [frame, setFrame] = useState<Frame>('month')

  const frames = useMemo<Record<Frame, FrameConfig>>(() => {
    const now = new Date()
    const todayStr = format(now, 'yyyy-MM-dd')
    const weekStart = startOfWeek(now, { weekStartsOn: 1 })
    const monthStart = startOfMonth(now)
    return {
      today: {
        label: t('today'),
        filter: (r) => String(r.reservation_date) === todayStr,
      },
      week: {
        label: t('week'),
        filter: (r) => {
          const d = parseISO(String(r.reservation_date))
          return !isBefore(d, weekStart) && !isAfter(d, addDays(now, 1))
        },
      },
      month: {
        label: t('month'),
        filter: (r) => {
          const d = parseISO(String(r.reservation_date))
          return !isBefore(d, monthStart) && !isAfter(d, addDays(now, 1))
        },
      },
      all: {
        label: t('all'),
        filter: () => true,
      },
    }
  }, [t])

  const { data: restaurants } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
    enabled: !!user,
  })
  const restaurantId: string | undefined = restaurants?.[0]?.id

  const { data: allRes = [], isLoading } = useQuery<Reservation[]>({
    queryKey: ['all-reservations', restaurantId],
    queryFn: () =>
      fetchAllReservations((url, config) => api.get(url, config), restaurantId as string),
    enabled: !!restaurantId,
    staleTime: 2 * 60 * 1000,
  })

  const reservations = useMemo(
    () => allRes.filter(frames[frame].filter),
    [allRes, frame, frames]
  )

  const total = reservations.length
  const confirmed = reservations.filter((r) => r.status === 'confirmed').length
  const completed = reservations.filter((r) => r.status === 'completed').length
  const cancelled = reservations.filter((r) => r.status === 'cancelled').length
  const noShow = reservations.filter((r) => r.status === 'no_show').length
  const pending = reservations.filter((r) => r.status === 'pending').length

  const totalGuests = reservations.reduce((s, r) => s + r.party_size, 0)
  const avgParty = total > 0 ? (totalGuests / total).toFixed(1) : '—'
  const confirmRate = pct(confirmed + completed, total)
  const noShowRate = pct(noShow, total)

  const statusRows = [
    { label: t('confirmed'),      count: confirmed, colorKey: 'confirmed' },
    { label: t('completed'),      count: completed, colorKey: 'completed' },
    { label: t('pendingLabel'),   count: pending,   colorKey: 'pending'   },
    { label: t('cancelled'),      count: cancelled, colorKey: 'cancelled' },
    { label: t('noShowBarLabel'), count: noShow,    colorKey: 'no_show'   },
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>

      {/* ── Header ── */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
        <div>
          <h1
            className="font-serif"
            style={{ fontSize: 26, fontWeight: 500, letterSpacing: '-.025em', color: 'var(--ink)', lineHeight: 1.05, marginBottom: 4 }}
          >
            {t('title')}
          </h1>
          <p style={{ fontSize: 13.5, color: 'var(--ink-3)' }}>{t('subtitle')}</p>
        </div>

        {/* Frame tabs */}
        <div
          style={{
            display: 'flex',
            gap: 2,
            background: 'var(--line-2)',
            borderRadius: 10,
            padding: 3,
          }}
        >
          {(Object.entries(frames) as [Frame, FrameConfig][]).map(([key, cfg]) => (
            <button
              key={key}
              onClick={() => setFrame(key)}
              style={{
                padding: '5px 12px',
                borderRadius: 8,
                fontSize: 12.5,
                fontWeight: 500,
                cursor: 'pointer',
                background: frame === key ? 'var(--paper)' : 'transparent',
                color: frame === key ? 'var(--ink)' : 'var(--ink-3)',
                border: frame === key ? '.5px solid var(--line)' : 'none',
                boxShadow: frame === key ? '0 1px 3px rgba(0,0,0,.06)' : 'none',
                transition: 'all 180ms',
              }}
            >
              {cfg.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Stats grid ── */}
      <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))' }}>
        <StatCard
          title={t('totalReservations')}
          value={total}
          sub={`${totalGuests} ${t('diners')}`}
          icon={CalendarCheck}
          loading={isLoading}
        />
        <StatCard
          title={t('confirmed')}
          value={confirmed}
          sub={`${pct(confirmed, total)}% ${t('ofTotal')}`}
          icon={TrendingUp}
          loading={isLoading}
          accent
        />
        <StatCard
          title={t('completed')}
          value={completed}
          sub={`${pct(completed, total)}% ${t('ofTotal')}`}
          icon={CheckCircle2}
          loading={isLoading}
        />
        <StatCard
          title={t('cancelled')}
          value={cancelled}
          sub={`${pct(cancelled, total)}% ${t('ofTotal')}`}
          icon={XCircle}
          loading={isLoading}
        />
        <StatCard
          title={t('noShow')}
          value={noShow}
          sub={t('noShowRate', { rate: noShowRate })}
          icon={AlertCircle}
          loading={isLoading}
        />
        <StatCard
          title={t('avgDiners')}
          value={avgParty}
          sub={t('confirmRate', { rate: confirmRate })}
          icon={Users}
          loading={isLoading}
        />
      </div>

      {/* ── Status breakdown ── */}
      <div
        style={{
          background: 'var(--paper)',
          border: '.5px solid var(--line)',
          borderRadius: 14,
          padding: '20px 24px',
        }}
      >
        <p
          style={{
            fontSize: 13,
            fontWeight: 600,
            color: 'var(--ink)',
            marginBottom: 20,
          }}
        >
          {t('breakdown')}
        </p>

        {isLoading ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Shimmer w={100} h={13} />
                  <Shimmer w={60} h={13} />
                </div>
                <Shimmer w="100%" h={6} radius={99} />
              </div>
            ))}
          </div>
        ) : total === 0 ? (
          <p style={{ fontSize: 13, color: 'var(--ink-3)', textAlign: 'center', padding: '24px 0' }}>
            {t('noData')}
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            {statusRows.map(({ label, count, colorKey }, i) => (
              <BarRow
                key={label}
                label={label}
                count={count}
                total={total}
                colorKey={colorKey}
                delay={i * 80}
              />
            ))}
          </div>
        )}
      </div>

      {/* ── KPIs ── */}
      {!isLoading && total > 0 && (
        <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))' }}>
          <KpiPill
            label={t('attendanceRate')}
            value={`${confirmRate}%`}
            sub={t('confirmedPlusDone')}
          />
          <KpiPill
            label={t('noShowRateLabel')}
            value={`${noShowRate}%`}
            sub={noShowRate > 10 ? t('aboveThreshold') : t('withinRange')}
            warn={noShowRate > 10}
          />
          <KpiPill
            label={t('totalGuests')}
            value={totalGuests.toLocaleString(locale)}
            sub={`${avgParty} ${t('avgPerRes')}`}
          />
        </div>
      )}
    </div>
  )
}
