'use client'

import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useMemo, useState } from 'react'
import { useForm, Controller } from 'react-hook-form'
import { AuthShell } from '@/components/auth/AuthShell'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'

interface ResetForm {
  password: string
  confirm: string
}

export default function ResetPasswordPage() {
  const router = useRouter()
  const params = useSearchParams()
  const token = useMemo(() => params.get('token') ?? '', [params])
  const t = useTranslations('auth')
  const tCommon = useTranslations('common')
  const [serverError, setServerError] = useState('')

  const { control, handleSubmit, watch, formState: { isSubmitting } } = useForm<ResetForm>()
  const password = watch('password', '')

  async function onSubmit(data: ResetForm) {
    if (!token) {
      setServerError(t('missingToken'))
      return
    }
    if (data.password !== data.confirm) {
      setServerError(t('passwordMismatch'))
      return
    }
    try {
      setServerError('')
      await api.post('/auth/reset-password', { token, new_password: data.password })
      router.push('/login')
    } catch (e) {
      setServerError(getErrorMessage(e))
    }
  }

  return (
    <AuthShell
      headline={<>{t('resetShellPre')}<br /><em style={{ color: 'var(--accent-2)', fontStyle: 'italic' }}>{t('resetShellAccent')}</em></>}
      sub={t('resetSub')}
    >
      <h1
        className="font-serif font-medium leading-[.97]"
        style={{ fontSize: 'clamp(26px, 4vw, 36px)', letterSpacing: '-.025em', color: 'var(--ink)', marginBottom: 6 }}
      >
        {t('resetH1Pre')} <em style={{ fontStyle: 'italic', color: 'var(--accent)' }}>{t('resetH1Accent')}</em>
      </h1>
      <p className="mb-7 text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>
        {t('resetFormSub')}
      </p>

      <form onSubmit={handleSubmit(onSubmit)}>
        <Controller
          name="password"
          control={control}
          rules={{ required: true, minLength: 8 }}
          render={({ field, fieldState }) => (
            <FloatingInput
              {...field}
              label={t('newPassword')}
              type="password"
              error={fieldState.error ? t('pwMinChars') : undefined}
            />
          )}
        />
        <Controller
          name="confirm"
          control={control}
          rules={{ required: true, validate: (v) => v === password || t('passwordMismatch') }}
          render={({ field, fieldState }) => (
            <FloatingInput
              {...field}
              label={t('confirmPassword')}
              type="password"
              showValid={!!field.value && !fieldState.error}
              error={fieldState.error?.message}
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
          {isSubmitting ? tCommon('saving') : t('savePassword')}
        </button>
      </form>

      <p className="mt-6 text-center text-[13px]" style={{ color: 'var(--ink-3)' }}>
        <Link href="/login" className="font-medium transition-colors" style={{ color: 'var(--accent)' }}>
          {t('backToLogin')}
        </Link>
      </p>
    </AuthShell>
  )
}
