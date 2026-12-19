'use client'

import { useEffect, useState } from 'react'
import { useTranslations } from 'next-intl'
import type { User } from '@opendine/types'
import { getErrorMessage } from '@/lib/api'
import { sendPhoneCode, verifyPhoneCode } from '@/lib/phoneVerification'
import { useAuthStore } from '@/store/auth'
import { FloatingInput } from '@/components/ui/FloatingInput'

type Phase = 'idle' | 'phone' | 'code'

interface PhoneVerificationProps {
  user: User
  /** The API already texted a code (signup), so open on the code field and send nothing. */
  startInCodeStep?: boolean
  /** Called when the diner skips verifying for now. Skip is shown only when this is given. */
  onDone?: () => void
  /** Called with the account as the API now holds it (new phone, or verified). */
  onUserChange?: (user: User) => void
}

const linkClass = 'text-[13px] font-medium disabled:opacity-60'

export function PhoneVerification({ user, startInCodeStep = false, onDone, onUserChange }: PhoneVerificationProps) {
  const t = useTranslations('phoneVerification')
  const [current, setCurrent] = useState(user)
  // The parent owns the account; follow it when it hands over a newer one.
  useEffect(() => setCurrent(user), [user])
  const [phase, setPhase] = useState<Phase>(startInCodeStep ? 'code' : 'idle')
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(action: () => Promise<void>) {
    setError('')
    setBusy(true)
    try {
      await action()
    } catch (e) {
      setError(getErrorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const send = (newPhone?: string) =>
    run(async () => {
      await sendPhoneCode(newPhone)
      if (newPhone) {
        const changed = { ...current, phone: newPhone, phone_verified: false }
        setCurrent(changed)
        onUserChange?.(changed)
      }
      setCode('')
      setPhase('code')
    })

  const confirm = () =>
    run(async () => {
      const updated = await verifyPhoneCode(code.trim())
      setCurrent(updated)
      useAuthStore.getState().setAuth(updated)
      onUserChange?.(updated)
      setPhase('idle')
    })

  const verified = !!current.phone_verified

  return (
    <section
      className="mb-6 rounded-xl border bg-white p-4"
      style={{ borderColor: '#e7e5e4' }}
      aria-label={t('title')}
    >
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold" style={{ color: '#1c1917' }}>
            {t(startInCodeStep && !verified ? 'offerTitle' : 'title')}
          </h2>
          {current.phone ? (
            <p className="mt-0.5 font-mono text-sm" style={{ color: '#44403c' }}>{current.phone}</p>
          ) : (
            <p className="mt-0.5 text-sm" style={{ color: '#78716c' }}>{t('noPhone')}</p>
          )}
        </div>
        {verified && (
          <span
            className="shrink-0 rounded-md px-2 py-0.5 text-xs font-semibold"
            style={{ background: '#dcfce7', color: '#15803d' }}
          >
            {t('verified')}
          </span>
        )}
      </div>

      {!verified && phase === 'idle' && (
        <div className="mt-3">
          {current.phone && (
            <p className="mb-2 text-[13px]" style={{ color: '#78716c' }}>{t('unverifiedNote')}</p>
          )}
          <div className="flex gap-4">
            {current.phone && (
              <button type="button" disabled={busy} onClick={() => send()} className={linkClass} style={{ color: '#ea580c' }}>
                {t('verify')}
              </button>
            )}
            <button type="button" disabled={busy} onClick={() => setPhase('phone')} className={linkClass} style={{ color: '#78716c' }}>
              {t('change')}
            </button>
          </div>
        </div>
      )}

      {!verified && phase === 'phone' && (
        <form
          className="mt-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (phone.trim()) void send(phone.trim())
          }}
        >
          <FloatingInput
            label={t('phoneLabel')}
            aria-label={t('phoneLabel')}
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
          <p className="-mt-2 mb-3 text-xs" style={{ color: '#78716c' }}>{t('phoneHint')}</p>
          <div className="flex gap-4">
            <button type="submit" disabled={busy || !phone.trim()} className={linkClass} style={{ color: '#ea580c' }}>
              {t('sendCode')}
            </button>
            <button type="button" disabled={busy} onClick={() => setPhase('idle')} className={linkClass} style={{ color: '#78716c' }}>
              {t('cancel')}
            </button>
          </div>
        </form>
      )}

      {!verified && phase === 'code' && (
        <form
          className="mt-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (code.trim()) void confirm()
          }}
        >
          {startInCodeStep && (
            <p className="mb-1 text-[13px]" style={{ color: '#78716c' }}>{t('offerNote')}</p>
          )}
          <p className="mb-2 text-[13px]" style={{ color: '#78716c' }}>{t('codeSent')}</p>
          <FloatingInput
            label={t('codeLabel')}
            aria-label={t('codeLabel')}
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={10}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
          />
          <div className="flex gap-4">
            <button type="submit" disabled={busy || code.length < 4} className={linkClass} style={{ color: '#ea580c' }}>
              {t('confirm')}
            </button>
            <button type="button" disabled={busy} onClick={() => send()} className={linkClass} style={{ color: '#78716c' }}>
              {t('resend')}
            </button>
            {startInCodeStep && onDone && (
              <button type="button" disabled={busy} onClick={onDone} className={linkClass} style={{ color: '#78716c' }}>
                {t('skip')}
              </button>
            )}
          </div>
        </form>
      )}

      {error && (
        <p role="alert" className="mt-3 text-[13px]" style={{ color: '#b91c1c' }}>{error}</p>
      )}
    </section>
  )
}
