'use client'

import { useMemo } from 'react'

const COLORS = ['#d4501a', '#f4a458', '#6b8e4e', '#4f7a3a', '#c0492b', '#2f6bb5', '#faf7f2']

interface ConfettiProps {
  active: boolean
  count?: number
}

export function Confetti({ active, count = 36 }: ConfettiProps) {
  const particles = useMemo(() => {
    if (!active) return []
    return Array.from({ length: count }, (_, i) => ({
      id:    i,
      color: COLORS[i % COLORS.length],
      left:  10 + Math.random() * 80,
      delay: Math.random() * 0.8,
      dur:   1.8 + Math.random() * 1.2,
      size:  6 + Math.random() * 8,
      shape: Math.random() > 0.5 ? '50%' : '2px',
    }))
  }, [active, count])

  if (!active || !particles.length) return null

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" style={{ zIndex: 20 }}>
      {particles.map(p => (
        <div
          key={p.id}
          className="absolute rounded-sm"
          style={{
            left:              `${p.left}%`,
            top:               0,
            width:             p.size,
            height:            p.size,
            background:        p.color,
            borderRadius:      p.shape,
            animationName:     'fall',
            animationDuration: `${p.dur}s`,
            animationDelay:    `${p.delay}s`,
            animationFillMode: 'forwards',
            animationTimingFunction: 'linear',
          }}
        />
      ))}
    </div>
  )
}
