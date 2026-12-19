'use client'

import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useState } from 'react'
import { useForm, Controller } from 'react-hook-form'
import { AuthShell } from '@/components/auth/AuthShell'
import { FloatingInput } from '@/components/ui/FloatingInput'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { homeRouteForRole } from '@/lib/postAuthRoute'
import { postSignupRoute } from '@/lib/phoneVerification'

interface RegisterForm {
  email: string
  password: string
  full_name: string
  phone: string
  role: 'diner' | 'restaurant_admin'
}

function PrimaryBtn({ loading, children, onClick, type = 'button' }: { loading?: boolean; children: React.ReactNode; onClick?: () => void; type?: 'button' | 'submit' }) {
  return (
    <button
      type={type}
      disabled={!!loading}
      onClick={onClick}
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

function StepDots({ step, total }: { step: number; total: number }) {
  return (
    <div className="mb-6 flex gap-1.5">
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          className="block h-1.5 w-1.5 rounded-full transition-all duration-300"
          style={
            i < step
              ? { background: 'var(--green)', transform: 'none' }
              : i === step
              ? { background: 'var(--accent)', transform: 'scale(1.3)' }
              : { background: 'var(--line)', border: '.5px solid var(--line)' }
          }
        />
      ))}
    </div>
  )
}

function pwStrength(pw: string): 0 | 1 | 2 | 3 {
  if (pw.length < 6) return 0
  let score = 0
  if (pw.length >= 8) score++
  if (/[A-Z]/.test(pw) || /[0-9]/.test(pw)) score++
  if (/[^a-zA-Z0-9]/.test(pw)) score++
  return Math.min(score, 3) as 0 | 1 | 2 | 3
}

const PW_COLORS = ['var(--line)', 'var(--red)', 'var(--accent-2)', 'var(--green)']

export default function RegisterPage() {
  const router = useRouter()
  const { setAuth } = useAuthStore()
  const t = useTranslations('auth')
  const tPhone = useTranslations('phoneVerification')
  const tCommon = useTranslations('common')
  const PW_LABELS = ['', t('pwWeak'), t('pwMedium'), t('pwStrong')]
  const [step, setStep] = useState(0)
  const [error, setError] = useState('')
  const [pwValue, setPwValue] = useState('')

  const { control, handleSubmit, formState: { isSubmitting }, setValue, watch } = useForm<RegisterForm>({
    defaultValues: { role: 'restaurant_admin' },
  })

  const role = watch('role')
  const strength = pwStrength(pwValue)
  // Reservations and takeaway are separate products with separate panels, so
  // the product is chosen here, before anything is created. Takeaway has its
  // own signup (it creates the bar in the same step), so choosing it leaves
  // this form rather than becoming a third `role`.
  const [wantsTakeaway, setWantsTakeaway] = useState(false)

  async function onSubmit(data: RegisterForm) {
    try {
      setError('')
      const res = await api.post('/auth/register', data)
      setAuth(res.data.user)
      if (data.role === 'restaurant_admin') {
        // The restaurant is created one page on, in onboarding.
        router.push('/onboarding')
        return
      }
      const detour = postSignupRoute(data.role, res.data.phone_code_sent)
      if (detour) {
        router.push(detour)
        return
      }
      router.push(homeRouteForRole(data.role) ?? '/dashboard')
    } catch (e) {
      setError(getErrorMessage(e))
    }
  }

  const STEP_TITLES = [
    { title: t('step0Title'), sub: t('step0Sub') },
    { title: t('step1Title'), sub: t('step1Sub') },
    { title: t('step2Title'), sub: t('step2Sub') },
  ]

  // No space is written between the accent and registerShellPost: each language's
  // message starts with its own, and Chinese, which separates nothing, has none.
  return (
    <AuthShell
      headline={<>{t('registerShellPre')}<br /><em style={{ color: 'var(--accent-2)', fontStyle: 'italic' }}>{t('registerShellAccent')}</em>{t('registerShellPost')}</>}
      sub={t('registerSub')}
    >
      <StepDots step={step} total={3} />

      <h1
        className="font-serif font-medium leading-[.97]"
        style={{ fontSize: 'clamp(26px, 4vw, 36px)', letterSpacing: '-.025em', color: 'var(--ink)', marginBottom: 6 }}
      >
        {STEP_TITLES[step].title}
      </h1>
      <p className="mb-7 text-sm leading-relaxed" style={{ color: 'var(--ink-3)' }}>
        {STEP_TITLES[step].sub}
      </p>

      <form onSubmit={handleSubmit(onSubmit)}>
        {/* Step 0 — role */}
        {step === 0 && (
          <div key={0} className="space-y-3" style={{ animation: 'page-in .3s cubic-bezier(.2,.8,.2,1)' }}>
            {([
              { value: 'restaurant_admin', label: t('roleOwnerLabel'), sub: t('roleOwnerSub') },
              { value: 'takeaway', label: t('roleTakeawayLabel'), sub: t('roleTakeawaySub') },
              { value: 'diner', label: t('roleDinerLabel'), sub: t('roleDinerSub') },
            ] as const).map((opt) => {
              const selected = opt.value === 'takeaway' ? wantsTakeaway : !wantsTakeaway && role === opt.value
              return (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  if (opt.value === 'takeaway') {
                    setWantsTakeaway(true)
                  } else {
                    setWantsTakeaway(false)
                    setValue('role', opt.value)
                  }
                }}
                className="flex w-full items-start gap-4 rounded-xl p-4 text-start transition-all duration-200"
                style={
                  selected
                    ? {
                        background: 'color-mix(in oklab, var(--accent) 8%, var(--paper))',
                        border: '1.5px solid var(--accent)',
                      }
                    : {
                        background: 'var(--paper)',
                        border: '.5px solid var(--line)',
                      }
                }
              >
                <span
                  className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border-2 transition-colors"
                  style={
                    selected
                      ? { borderColor: 'var(--accent)', background: 'var(--accent)' }
                      : { borderColor: 'var(--line)' }
                  }
                >
                  {selected && <span className="block h-1.5 w-1.5 rounded-full bg-white" />}
                </span>
                <div>
                  <p className="text-[14px] font-medium" style={{ color: 'var(--ink)' }}>{opt.label}</p>
                  <p className="text-[12.5px]" style={{ color: 'var(--ink-3)' }}>{opt.sub}</p>
                </div>
              </button>
              )
            })}

            <PrimaryBtn
              onClick={() => {
                if (wantsTakeaway) router.push('/takeaway/signup')
                else setStep(1)
              }}
            >
              {tCommon('continue')}
            </PrimaryBtn>
          </div>
        )}

        {/* Step 1 — identity */}
        {step === 1 && (
          <div key={1} style={{ animation: 'page-in .3s cubic-bezier(.2,.8,.2,1)' }}>
            <Controller
              name="full_name"
              control={control}
              rules={{ required: true }}
              render={({ field, fieldState }) => (
                <FloatingInput
                  {...field}
                  label={t('fullName')}
                  showValid={!!field.value && !fieldState.error}
                  error={fieldState.error ? t('nameRequired') : undefined}
                />
              )}
            />
            <Controller
              name="email"
              control={control}
              rules={{ required: true }}
              render={({ field, fieldState }) => (
                <FloatingInput
                  {...field}
                  label={t('email')}
                  type="email"
                  showValid={!!field.value && !fieldState.error}
                  error={fieldState.error ? t('emailRequired') : undefined}
                />
              )}
            />
            <Controller
              name="phone"
              control={control}
              render={({ field }) => (
                <>
                  <FloatingInput {...field} label={t('phone')} type="tel" />
                  <p className="-mt-2 mb-4 text-xs" style={{ color: 'var(--ink-3)' }}>{tPhone('phoneHint')}</p>
                </>
              )}
            />
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setStep(0)}
                className="flex-1 rounded-xl border py-3.5 text-[14px] font-medium transition-colors hover:bg-[var(--line-2)]"
                style={{ borderColor: 'var(--line)', borderWidth: '.5px', color: 'var(--ink-2)' }}
              >
                {tCommon('back')}
              </button>
              <div className="flex-[2]">
                <PrimaryBtn onClick={() => setStep(2)}>{tCommon('continue')}</PrimaryBtn>
              </div>
            </div>
          </div>
        )}

        {/* Step 2 — password */}
        {step === 2 && (
          <div key={2} style={{ animation: 'page-in .3s cubic-bezier(.2,.8,.2,1)' }}>
            <Controller
              name="password"
              control={control}
              rules={{ required: true, minLength: 8 }}
              render={({ field, fieldState }) => (
                <>
                  <FloatingInput
                    {...field}
                    label={t('password')}
                    type="password"
                    showValid={strength >= 2 && !fieldState.error}
                    error={fieldState.error ? t('pwMinChars') : undefined}
                    onChange={(e) => {
                      field.onChange(e)
                      setPwValue(e.target.value)
                    }}
                  />
                  {pwValue && (
                    <div className="mb-4 -mt-2">
                      <div className="flex gap-1">
                        {[1, 2, 3].map((bar) => (
                          <div
                            key={bar}
                            className="h-[3px] flex-1 rounded-sm transition-colors duration-300"
                            style={{ background: strength >= bar ? PW_COLORS[strength] : 'var(--line)' }}
                          />
                        ))}
                      </div>
                      {strength > 0 && (
                        <p className="mt-1 text-[11.5px]" style={{ color: PW_COLORS[strength] }}>
                          {PW_LABELS[strength]}
                        </p>
                      )}
                    </div>
                  )}
                </>
              )}
            />

            {error && (
              <div
                className="mb-4 rounded-xl px-3.5 py-2.5 text-[13px] leading-snug"
                style={{
                  background: 'color-mix(in oklab, var(--red) 8%, var(--paper))',
                  border: '.5px solid color-mix(in oklab, var(--red) 25%, var(--line))',
                  color: 'var(--red)',
                }}
              >
                {error}
              </div>
            )}

            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="flex-1 rounded-xl border py-3.5 text-[14px] font-medium transition-colors hover:bg-[var(--line-2)]"
                style={{ borderColor: 'var(--line)', borderWidth: '.5px', color: 'var(--ink-2)' }}
              >
                {tCommon('back')}
              </button>
              <div className="flex-[2]">
                <PrimaryBtn loading={isSubmitting} type="submit">
                  {isSubmitting ? t('creatingAccount') : t('createAccountBtn')}
                </PrimaryBtn>
              </div>
            </div>
          </div>
        )}
      </form>

      <div className="mt-6 flex flex-col items-center gap-3 text-[13px]" style={{ color: 'var(--ink-3)' }}>
        <p>
          {t('hasAccountText')}{' '}
          <Link href="/login" className="font-medium transition-colors" style={{ color: 'var(--accent)' }}>
            {t('signInLink')}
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
