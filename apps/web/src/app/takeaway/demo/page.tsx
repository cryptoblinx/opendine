'use client'

import { useState } from 'react'
import { useTranslations } from 'next-intl'
import { BarChart3, Bell, KeyRound, QrCode, ShoppingCart, UtensilsCrossed } from 'lucide-react'

const STEPS = [
  { icon: KeyRound, key: 'demoStepAccess' },
  { icon: UtensilsCrossed, key: 'demoStepMenu' },
  { icon: QrCode, key: 'demoStepQr' },
  { icon: ShoppingCart, key: 'demoStepOrder' },
  { icon: Bell, key: 'demoStepAlert' },
  { icon: BarChart3, key: 'demoStepStats' },
] as const

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export default function TakeawayDemoPage() {
  const t = useTranslations('takeaway')
  const [loading, setLoading] = useState(false)

  function startDemo() {
    setLoading(true)
    localStorage.setItem('demo_mode', 'true')
    // Full navigation: Safari sets the httpOnly cookie correctly on a
    // top-level request to the API, then the API redirects to /takeaway/dashboard
    window.location.href = `${API_URL}/api/v1/demo/start`
  }

  return (
    <div className="min-h-screen bg-stone-950 flex flex-col items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <div className="flex justify-center mb-6">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold tracking-wider uppercase bg-orange-500/15 text-orange-400 border border-orange-500/25 rounded-full px-4 py-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-orange-400 animate-pulse" />
            {t('demoBadge')}
          </span>
        </div>

        <h1 className="text-white text-3xl font-bold text-center leading-tight mb-2">{t('demoTitle')}</h1>
        <p className="text-stone-400 text-sm text-center mb-8">{t('demoSubtitle')}</p>

        <ul className="bg-stone-900 rounded-2xl border border-stone-800 p-5 mb-6 space-y-3">
          {STEPS.map(({ icon: Icon, key }) => (
            <li key={key} className="flex items-center gap-3">
              <Icon className="h-4 w-4 text-orange-400 shrink-0" aria-hidden="true" />
              <span className="text-sm text-stone-300">{t(key)}</span>
            </li>
          ))}
        </ul>

        <button
          onClick={startDemo}
          disabled={loading}
          className="w-full bg-orange-500 hover:bg-orange-400 disabled:opacity-60 text-white font-bold text-base rounded-2xl py-4 transition-colors"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" className="opacity-25" />
                <path fill="currentColor" d="M4 12a8 8 0 018-8v8z" className="opacity-75" />
              </svg>
              {t('demoStarting')}
            </span>
          ) : (
            t('demoStart')
          )}
        </button>

        <p className="text-stone-600 text-xs text-center mt-4">{t('demoFootnote')}</p>
      </div>
    </div>
  )
}
