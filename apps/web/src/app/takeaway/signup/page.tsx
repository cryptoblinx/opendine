'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { Eye, EyeOff } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { api, apiErrorDetail } from '@/lib/api'
import { isBlankTaxId, normalizeTaxId } from '@/lib/taxId'
import { APP_NAME, PRIVACY_URL, TERMS_URL } from '@/lib/siteUrl'
import { useAuthStore } from '@/store/auth'

export default function TakeawaySignupPage() {
  const router = useRouter()
  const t = useTranslations('takeaway')
  const setAuth = useAuthStore(state => state.setAuth)
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [form, setForm] = useState({
    business_name: '',
    tax_id: '',
    full_name: '',
    email: '',
    password: '',
    phone: '',
    neighborhood: '',
  })

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(prev => ({ ...prev, [k]: e.target.value }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    // The API checks it too; this only says so in the owner's language first.
    const taxId = isBlankTaxId(form.tax_id) ? undefined : normalizeTaxId(form.tax_id)
    if (taxId === null) {
      setError(t('signupTaxIdInvalid'))
      return
    }
    setLoading(true)
    try {
      const res = await api.post('/takeaway/signup', {
        business_name: form.business_name,
        tax_id: taxId,
        full_name: form.full_name,
        email: form.email,
        password: form.password,
        phone: form.phone || undefined,
        neighborhood: form.neighborhood || undefined,
      })
      setAuth(res.data.user)
      router.push('/takeaway/dashboard')
    } catch (err: unknown) {
      setError(apiErrorDetail(err) ?? t('signupError'))
    } finally {
      setLoading(false)
    }
  }

  const inputClass =
    'w-full px-4 py-3 rounded-xl border border-stone-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-orange-400 focus:border-transparent'

  return (
    <div className="min-h-screen bg-[#F9F5F0] flex flex-col items-center justify-center px-4 py-12">
      <Link href="/" className="text-2xl font-bold text-orange-500 mb-2">
        {APP_NAME}
      </Link>
      <h1 className="text-xl font-bold text-stone-900 mb-1">{t('signupTitle')}</h1>
      <p className="text-sm text-stone-500 mb-6">{t('signupSubtitle')}</p>

      <div className="bg-white rounded-2xl border border-stone-100 shadow-sm p-6 w-full max-w-sm">
        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupBusinessName')} <span className="text-red-500">*</span>
            </label>
            <input
              className={inputClass}
              placeholder={t('signupBusinessNamePlaceholder')}
              value={form.business_name}
              onChange={set('business_name')}
              required
            />
          </div>
          <div>
            <label htmlFor="tax_id" className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupTaxId')}{' '}
              <span className="text-stone-400 font-normal">{t('signupOptional')}</span>
            </label>
            <input
              id="tax_id"
              className={inputClass}
              value={form.tax_id}
              onChange={set('tax_id')}
              autoComplete="off"
              autoCapitalize="characters"
              spellCheck={false}
              aria-describedby="tax_id_hint"
            />
            <p id="tax_id_hint" className="mt-1 text-xs text-stone-400">
              {t('signupTaxIdHint')}
            </p>
          </div>
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupFullName')} <span className="text-red-500">*</span>
            </label>
            <input
              className={inputClass}
              placeholder={t('signupFullNamePlaceholder')}
              value={form.full_name}
              onChange={set('full_name')}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupEmail')} <span className="text-red-500">*</span>
            </label>
            <input
              className={inputClass}
              type="email"
              placeholder="you@example.com"
              value={form.email}
              onChange={set('email')}
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupPassword')} <span className="text-red-500">*</span>
            </label>
            <div className="relative">
              <input
                className={inputClass}
                type={showPassword ? 'text' : 'password'}
                placeholder={t('signupPasswordPlaceholder')}
                value={form.password}
                onChange={set('password')}
                minLength={8}
                required
              />
              <button
                type="button"
                className="absolute end-3 top-1/2 -translate-y-1/2 text-stone-400"
                onClick={() => setShowPassword(v => !v)}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupPhone')}{' '}
              <span className="text-stone-400 font-normal">{t('signupOptional')}</span>
            </label>
            <input
              className={inputClass}
              type="tel"
              placeholder="+1 555 000 0000"
              value={form.phone}
              onChange={set('phone')}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-stone-500 mb-1">
              {t('signupNeighborhood')}{' '}
              <span className="text-stone-400 font-normal">{t('signupOptional')}</span>
            </label>
            <input
              className={inputClass}
              placeholder={t('signupNeighborhoodPlaceholder')}
              value={form.neighborhood}
              onChange={set('neighborhood')}
            />
          </div>
          {error && <p className="text-sm text-red-500 text-center">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold rounded-full py-3 text-sm transition-colors mt-2"
          >
            {loading ? t('signupSubmitting') : t('signupSubmit')}
          </button>
        </form>

        <div className="flex items-center gap-3 my-4">
          <div className="flex-1 h-px bg-stone-100" />
          <span className="text-xs text-stone-400">{t('signupHaveAccount')}</span>
          <div className="flex-1 h-px bg-stone-100" />
        </div>

        <div className="text-center">
          <Link href="/login" className="text-sm text-orange-500 font-medium">
            {t('signupLogin')}
          </Link>
        </div>
      </div>

      <p className="text-xs text-stone-400 mt-4 text-center max-w-xs">
        {t.rich('signupDisclaimer', {
          reservations: (chunks) => <Link href="/register" className="text-orange-500">{chunks}</Link>,
        })}
      </p>
      {(TERMS_URL || PRIVACY_URL) && (
        <p className="text-xs text-stone-400 mt-2 text-center max-w-xs">
          {t.rich('signupConsent', {
            terms: (chunks) => (TERMS_URL ? <a href={TERMS_URL} className="text-orange-500 underline">{chunks}</a> : <>{chunks}</>),
            privacy: (chunks) => (PRIVACY_URL ? <a href={PRIVACY_URL} className="text-orange-500 underline">{chunks}</a> : <>{chunks}</>),
          })}
        </p>
      )}
    </div>
  )
}
