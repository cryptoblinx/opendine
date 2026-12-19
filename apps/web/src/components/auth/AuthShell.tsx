'use client'

import { useEffect, useState } from 'react'
import { APP_NAME } from '@/lib/siteUrl'
import { LogoMark } from '@/components/layout/Wordmark'

/* ── Mini floor plan ─────────────────────────────────────────────────────── */
const TABLE_COUNT = 8
const CYCLE = ['free', 'reserved', 'seated', 'paying', 'free'] as const
type TableState = 'free' | 'reserved' | 'seated' | 'paying'

const STATE_STYLE: Record<TableState, React.CSSProperties> = {
  seated:   { background: 'color-mix(in oklab, var(--accent) 28%, transparent)',   border: '.5px solid color-mix(in oklab, var(--accent) 45%, transparent)' },
  reserved: { background: 'color-mix(in oklab, var(--accent-2) 22%, transparent)', border: '.5px solid color-mix(in oklab, var(--accent-2) 40%, transparent)' },
  paying:   { background: 'color-mix(in oklab, var(--accent-3) 25%, transparent)', border: '.5px solid color-mix(in oklab, var(--accent-3) 40%, transparent)' },
  free:     { background: 'rgba(255,255,255,.04)',                                  border: '.5px solid rgba(255,255,255,.09)' },
}

const STATUS_DOT: Record<TableState, string> = {
  seated:   'var(--accent-2)',
  reserved: 'var(--amber)',
  paying:   'var(--accent-3)',
  free:     'rgba(255,255,255,.18)',
}

function MiniFloor() {
  const [states, setStates] = useState<TableState[]>(() =>
    Array.from({ length: TABLE_COUNT }, (_, i) => {
      const s: TableState[] = ['free', 'seated', 'reserved', 'paying', 'seated', 'free', 'reserved', 'seated']
      return s[i % s.length]
    })
  )

  useEffect(() => {
    const id = setInterval(() => {
      const i = Math.floor(Math.random() * TABLE_COUNT)
      setStates(prev => {
        const next = [...prev]
        const cur = CYCLE.indexOf(next[i] as typeof CYCLE[number])
        next[i] = CYCLE[(cur + 1) % (CYCLE.length - 1)] as TableState
        return next
      })
    }, 2200)
    return () => clearInterval(id)
  }, [])

  return (
    <div
      className="pointer-events-none absolute inset-0"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(4, 1fr)',
        gridTemplateRows: 'repeat(2, 1fr)',
        gap: 12,
        padding: '56px 36px 48px',
        opacity: 0.35,
      }}
    >
      {states.map((s, i) => (
        <div
          key={i}
          className="relative rounded-2xl transition-all duration-700"
          style={STATE_STYLE[s]}
        >
          {/* Status dot */}
          <span
            className="absolute start-3 top-3 h-[6px] w-[6px] rounded-full transition-colors duration-700"
            style={{ background: STATUS_DOT[s] }}
          />
          {/* Table label */}
          <span
            className="absolute bottom-3 end-3 font-mono text-[9px] font-medium"
            style={{ color: 'rgba(255,255,255,.3)', letterSpacing: '.06em' }}
          >
            T{String(i + 1).padStart(2, '0')}
          </span>
        </div>
      ))}
    </div>
  )
}

/* ── Shell ───────────────────────────────────────────────────────────────── */
interface AuthShellProps {
  children: React.ReactNode
  headline: React.ReactNode
  sub: string
}

export function AuthShell({ children, headline, sub }: AuthShellProps) {
  return (
    <div className="grid min-h-screen md:[grid-template-columns:1fr_480px]">

      {/* Left — Live stage */}
      <div
        className="relative hidden h-full flex-col justify-between overflow-hidden p-10 md:flex"
        style={{ background: 'var(--night)', minHeight: '100vh' }}
      >
        {/* Gradient overlays */}
        <div
          className="pointer-events-none absolute inset-0 z-[1]"
          style={{
            background: [
              'radial-gradient(ellipse at 20% 70%, rgba(212,80,26,.22) 0%, transparent 55%)',
              'radial-gradient(ellipse at 80% 15%, rgba(244,164,88,.12) 0%, transparent 45%)',
              'radial-gradient(ellipse at 55% 45%, rgba(107,142,78,.08) 0%, transparent 40%)',
            ].join(', '),
          }}
        />

        {/* Floor plan */}
        <MiniFloor />

        {/* Brand */}
        <div className="relative z-[2] flex items-center gap-2.5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <LogoMark className="h-[22px] w-[22px] shrink-0" />
          <span className="text-[15px] font-semibold text-white">{APP_NAME}</span>
        </div>

        {/* Copy */}
        <div className="relative z-[2]">
          <h2
            className="font-serif font-medium leading-[.95] text-white"
            style={{ fontSize: 'clamp(30px, 3.2vw, 48px)', letterSpacing: '-.025em', marginBottom: 16 }}
          >
            {headline}
          </h2>
          <p style={{ fontSize: 15, color: 'rgba(255,255,255,.5)', lineHeight: 1.6, maxWidth: 380 }}>
            {sub}
          </p>

        </div>
      </div>

      {/* Right: form panel */}
      <div
        className="relative flex min-h-screen flex-col items-center justify-center px-6 py-10 sm:px-12"
        style={{ background: 'var(--paper)' }}
      >
        {/* Mobile brand */}
        <div className="mb-8 flex items-center gap-2.5 md:hidden">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <LogoMark className="h-[22px] w-[22px] shrink-0" />
          <span className="text-[15px] font-semibold" style={{ color: 'var(--ink)' }}>{APP_NAME}</span>
        </div>

        <div
          className="w-full max-w-[360px]"
          style={{ animation: 'page-in .32s cubic-bezier(.2,.8,.2,1)' }}
        >
          {children}
        </div>
      </div>
    </div>
  )
}

