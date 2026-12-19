'use client'

import Link from 'next/link'
import { useState } from 'react'
import { useForm, Controller } from 'react-hook-form'
import { AuthShell } from '@/components/auth/AuthShell'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'

interface ForgotPasswordForm {
  email: string
}

export default function ForgotPasswordPage() {
  const t = useTranslations('auth')
  const tCommon = useTranslations('common')
  const [serverError, setServerError] = useState('')
  const [sent, setSent] = useState(false)
  const [resetUrl, setResetUrl] = useState('')

  const { control, handleSubmit, formState: { isSubmitting } } = useForm<ForgotPasswordForm>()

  async function onSubmit(data: ForgotPasswordForm) {
    try {
      setServerError('')
      const res = await api.post('/auth/forgot-password', data)
      if (typeof res.data?.reset_url === 'string') {
        setResetUrl(res.data.reset_url)
      }
      setSent(true)
    } catch (e) {
      setServerError(getErrorMessage(e))
    }
  }

  return (
    <AuthShell
      headline={<>{t('forgotShellPre')}<br /><em style={{ color: 'var(--accent-2)', fontStyle: 'italic' }}>{t('forgotShellAccent')}</em></>}
      sub={t('forgotSub')}
    >
      {sent ? (
        <div
          className="flex flex-col items-center text-center"
          style={{ animation: 'fade-in .5s cubic-bezier(.2,.8,.2,1)' }}
        >
          {/* Animated check circle */}
          <div
            className="mb-5 flex h-16 w-16 items-center justify-center rounded-full"
            style={{
              background: 'color-mix(in oklab, var(--green) 14%, var(--paper))',
              border: '.5px solid color-mix(in oklab, var(--green) 30%, var(--line))',
            }}
          >
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="var(--green)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <polyline
                points="5 12 10 17 19 7"
                style={{ strokeDasharray: 40, strokeDashoffset: 40, animation: 'draw-check .6s .2s cubic-bezier(.2,.8,.2,1) forwards' }}
              />
            </svg>
          </div>

          <h1
            className="font-serif font-medium leading-tight"
            style={{ fontSize: 28, letterSpacing: '-.02em', color: 'var(--ink)', marginBottom: 8 }}
          >
            {t('checkEmail')}
          </h1>
          <p className="mb-6 text-sm leading-relaxed" style={{ color: 'var(--ink-3)', maxWidth: 300 }}>
            {t('checkEmailBody')}
          </p>

          {resetUrl && (
            <a
              href={resetUrl}
              className="mb-6 block break-all text-sm font-medium"
              style={{ color: 'var(--accent)' }}
            >
              {resetUrl}
            </a>
          )}

          <Link
            href="/login"
            className="text-[13.5px] font-medium transition-colors"
            style={{ color: 'var(--accent)' }}
          >
            {t('backToLogin')}
          </Link>
        </div>
      ) : (
        <>
          <h1
            className="font-serif font-medium leading-[.97]"
            style={{ fontSize: 'clamp(26px, 4vw, 36px)', letterSpacing: '-.025em', color: 'var(--ink)', marginBottom: 6 }}
          >
            {t('forgotH1Pre')} <em style={{ fontStyle: 'italic', color: 'var(--accent)' }}>{t('forgotH1Accent')}</em>
          </h1>
          <p className="mb-7 text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>
            {t('forgotFormSub')}
          </p>

          <form onSubmit={handleSubmit(onSubmit)}>
            <Controller
              name="email"
              control={control}
              rules={{ required: true }}
              render={({ field, fieldState }) => (
                <FloatingInput
                  {...field}
                  label={t('email')}
                  type="email"
                  error={fieldState.error ? t('emailRequired') : undefined}
                />
              )}
            />

            {serverError && (
              <div
                className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px] leading-snug"
                style={{
                  background: 'color-mix(in oklab, var(--red) 8%, var(--paper))',
                  border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))',
                  color: 'var(--red)',
                }}
              >
                {serverError}
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-xl py-3.5 text-[15px] font-semibold text-white transition-all hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-60"
              style={{
                background: 'var(--accent)',
                boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 70%, transparent)',
              }}
            >
              {isSubmitting && (
                <span
                  className="h-4 w-4 shrink-0 rounded-full border-2 border-white/35 border-t-white"
                  style={{ animation: 'spin .7s linear infinite' }}
                />
              )}
              {isSubmitting ? t('sending') : t('sendLink')}
            </button>
          </form>

          <div className="mt-6 flex flex-col items-center gap-3 text-[13px]" style={{ color: 'var(--ink-3)' }}>
            <Link href="/login" className="font-medium transition-colors" style={{ color: 'var(--accent)' }}>
              {t('backToLogin')}
            </Link>
            <Link
              href="/"
              className="font-mono text-[11.5px] tracking-[.04em] transition-colors hover:opacity-70"
              style={{ color: 'var(--ink-3)' }}
            >
              {tCommon('backToHome')}
            </Link>
          </div>
        </>
      )}
    </AuthShell>
  )
}
