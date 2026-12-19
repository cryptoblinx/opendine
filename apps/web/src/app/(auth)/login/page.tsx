'use client'

import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useState } from 'react'
import { useForm, Controller } from 'react-hook-form'
import { AuthShell } from '@/components/auth/AuthShell'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { loginErrorKey } from '@/lib/loginError'
import {
  dashboardRouteFor,
  homeRouteForRole,
  STAFF_CLOCK_ROUTE,
  staffHomeRoute,
  type StaffMembership,
} from '@/lib/postAuthRoute'
import { useAuthStore } from '@/store/auth'
import type { Restaurant } from '@opendine/types'

interface LoginForm {
  email: string
  password: string
}

function PrimaryBtn({ loading, children }: { loading?: boolean; children: React.ReactNode }) {
  return (
    <button
      type="submit"
      disabled={!!loading}
      className="relative flex w-full items-center justify-center gap-2 overflow-hidden rounded-xl py-3.5 text-[15px] font-semibold text-white transition-all duration-200 hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-60"
      style={{
        background: 'var(--accent)',
        boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 8px 24px -8px color-mix(in oklab, var(--accent) 70%, transparent)',
      }}
    >
      {loading && (
        <span
          className="h-4 w-4 shrink-0 rounded-full border-2 border-white/35 border-t-white"
          style={{ animation: 'spin .7s linear infinite' }}
        />
      )}
      {children}
    </button>
  )
}

export default function LoginPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const isDiner = searchParams.get('role') === 'diner'
  const { setAuth } = useAuthStore()
  const t = useTranslations('auth')
  const tCommon = useTranslations('common')
  const [error, setError] = useState('')

  const { control, handleSubmit, formState: { isSubmitting } } = useForm<LoginForm>()

  async function onSubmit(data: LoginForm) {
    try {
      setError('')
      const res = await api.post('/auth/login', data)
      setAuth(res.data.user)

      if (res.data.user.role === 'restaurant_admin') {
        const owned = await api
          .get<Restaurant[]>('/restaurants/me')
          .then((r) => r.data)
        // Routed by the product they actually own. This previously fell
        // through to /dashboard for everyone, stranding takeaway-bar owners on
        // the reservations dashboard.
        router.push(dashboardRouteFor(owned))
        return
      }
      if (res.data.user.role === 'restaurant_staff') {
        const memberships = await api
          .get<StaffMembership[]>('/staff/me/memberships')
          .then((r) => r.data)
        // Managers run the panel; everyone else only clocks in and out.
        router.push(staffHomeRoute(memberships) ?? STAFF_CLOCK_ROUTE)
        return
      }
      router.push(homeRouteForRole(res.data.user.role) ?? '/dashboard')
    } catch (e) {
      const key = loginErrorKey(e)
      setError(key ? t(key) : getErrorMessage(e))
    }
  }

  return (
    <AuthShell
      headline={<>{t('loginShellPre')}<br /><em style={{ color: 'var(--accent-2)', fontStyle: 'italic' }}>{t('loginShellAccent')}</em></>}
      sub={t('loginSub')}
    >
      <h1
        className="font-serif font-medium leading-[.97]"
        style={{ fontSize: 'clamp(28px, 4vw, 38px)', letterSpacing: '-.025em', color: 'var(--ink)', marginBottom: 6 }}
      >
        {t('loginH1Pre')} <em style={{ fontStyle: 'italic', color: 'var(--accent)' }}>{t('loginH1Accent')}</em>
      </h1>
      <p className="mb-7 text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>
        {isDiner ? t('dinerLoginSub') : t('ownerLoginSub')}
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
        <Controller
          name="password"
          control={control}
          rules={{ required: true }}
          render={({ field, fieldState }) => (
            <FloatingInput
              {...field}
              label={t('password')}
              type="password"
              error={fieldState.error ? t('passwordRequired') : undefined}
            />
          )}
        />

        <div className="mb-5 text-end">
          <Link
            href="/forgot-password"
            className="text-[13px] font-medium transition-colors"
            style={{ color: 'var(--accent)' }}
          >
            {t('forgotPasswordLink')}
          </Link>
        </div>

        {error && (
          <div
            className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px] leading-snug"
            style={{
              background: 'color-mix(in oklab, var(--red) 8%, var(--paper))',
              border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))',
              color: 'var(--red)',
              animation: 'slide-in .25s cubic-bezier(.2,.8,.2,1)',
            }}
          >
            {error}
          </div>
        )}

        <PrimaryBtn loading={isSubmitting}>{isSubmitting ? t('signingInBtn') : t('signInBtn')}</PrimaryBtn>
      </form>

      <div className="mt-6 flex flex-col items-center gap-3 text-[13px]" style={{ color: 'var(--ink-3)' }}>
        <p>
          {t('noAccountText')}{' '}
          <Link
            href={isDiner ? '/register?role=diner' : '/register'}
            className="font-medium transition-colors"
            style={{ color: 'var(--accent)' }}
          >
            {t('registerLink')}
          </Link>
        </p>
        <Link
          href="/"
          className="font-mono text-[11.5px] tracking-[.04em] transition-colors hover:opacity-70"
          style={{ color: 'var(--ink-3)' }}
        >
          {tCommon('backToHome')}
        </Link>
      </div>
    </AuthShell>
  )
}
