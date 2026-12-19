'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { CheckCircle2, Circle, ChevronRight } from 'lucide-react'
import { useTranslations } from 'next-intl'

interface Props {
  hasMenu: boolean
  hasOrders: boolean
}

export function OnboardingChecklist({ hasMenu, hasOrders }: Props) {
  const t = useTranslations('takeaway')
  const [qrVisited, setQrVisited] = useState(false)
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    setQrVisited(localStorage.getItem('qr_visited') === 'true')
    setDismissed(localStorage.getItem('onboarding_dismissed') === 'true')
  }, [])

  const steps = [
    {
      done: hasMenu,
      label: t('onboardingMenuLabel'),
      sub: t('onboardingMenuSub'),
      href: '/takeaway/dashboard/menu',
    },
    {
      done: qrVisited,
      label: t('onboardingQrLabel'),
      sub: t('onboardingQrSub'),
      href: '/takeaway/dashboard/qr',
    },
    {
      done: hasOrders,
      label: t('onboardingOrderLabel'),
      sub: t('onboardingOrderSub'),
      href: '/takeaway/dashboard/orders',
    },
  ]

  const allDone = steps.every(s => s.done)
  const completedCount = steps.filter(s => s.done).length

  if (dismissed || allDone) return null

  return (
    <div className="bg-white rounded-2xl border border-orange-100 shadow-sm overflow-hidden">
      {/* Header */}
      <div className="bg-orange-500 px-4 py-3 flex items-center justify-between">
        <div>
          <p className="text-white font-bold text-sm">{t('onboardingTitle')}</p>
          <p className="text-orange-100 text-xs">{t('onboardingProgress', { done: completedCount, total: steps.length })}</p>
        </div>
        <button
          onClick={() => {
            localStorage.setItem('onboarding_dismissed', 'true')
            setDismissed(true)
          }}
          className="text-orange-200 text-xs underline"
        >
          {t('onboardingSkip')}
        </button>
      </div>

      {/* Progress bar */}
      <div className="h-1 bg-orange-100">
        <div
          className="h-1 bg-orange-500 transition-all duration-500"
          style={{ width: `${(completedCount / 3) * 100}%` }}
        />
      </div>

      {/* Steps */}
      <div className="divide-y divide-stone-50">
        {steps.map((step, i) => (
          <Link
            key={i}
            href={step.href}
            className="flex items-center gap-3 px-4 py-3 hover:bg-stone-50 transition-colors"
          >
            {step.done ? (
              <CheckCircle2 size={20} className="text-green-500 flex-shrink-0" />
            ) : (
              <Circle size={20} className="text-stone-300 flex-shrink-0" />
            )}
            <div className="flex-1 min-w-0">
              <p className={`text-sm font-medium ${step.done ? 'text-stone-400 line-through' : 'text-stone-900'}`}>
                {step.label}
              </p>
              {!step.done && (
                <p className="text-xs text-stone-400">{step.sub}</p>
              )}
            </div>
            {!step.done && <ChevronRight size={14} className="text-stone-300 flex-shrink-0 rtl:rotate-180" />}
          </Link>
        ))}
      </div>
    </div>
  )
}
