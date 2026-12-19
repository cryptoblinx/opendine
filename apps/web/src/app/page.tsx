import Link from 'next/link'
import type { Metadata } from 'next'
import { getTranslations } from 'next-intl/server'
import { CalendarDays, ShoppingBag, Users } from 'lucide-react'

import { SiteFooter } from '@/components/layout/SiteFooter'
import { SiteNav } from '@/components/layout/SiteNav'
import { GITHUB_URL, SUPPORT_EMAIL } from '@/lib/siteUrl'

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('meta')
  return {
    title: { absolute: t('siteTitle') },
    description: t('siteDescription'),
    alternates: { canonical: '/' },
  }
}

const FEATURES = [
  { key: 'reservations', icon: CalendarDays },
  { key: 'takeaway', icon: ShoppingBag },
  { key: 'staff', icon: Users },
] as const

export default async function HomePage() {
  const t = await getTranslations('home')

  return (
    <div className="min-h-screen flex flex-col bg-[#F9F5F0]">
      <SiteNav />

      <main className="flex-1">
        <section className="max-w-5xl mx-auto px-6 pt-36 pb-20 lg:pt-44">
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-orange-700 mb-6">{t('eyebrow')}</p>
          <h1 className="font-epilogue text-4xl md:text-6xl font-black leading-[1.05] tracking-tight text-stone-900 max-w-3xl">
            {t('title')}
          </h1>
          <p className="mt-6 text-lg text-stone-600 leading-relaxed max-w-2xl">{t('subtitle')}</p>

          <div className="mt-10 flex flex-wrap items-center gap-3">
            <Link
              href="/register"
              className="rounded-lg bg-stone-900 px-6 py-3 font-epilogue text-sm font-bold text-white transition-colors hover:bg-stone-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
            >
              {t('ctaSignup')}
            </Link>
            <Link
              href="/login"
              className="rounded-lg border border-stone-300 bg-white px-6 py-3 font-epilogue text-sm font-semibold text-stone-800 transition-colors hover:border-stone-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
            >
              {t('ctaLogin')}
            </Link>
            <Link
              href="/discover"
              className="px-3 py-3 font-epilogue text-sm font-semibold text-orange-700 underline-offset-4 hover:underline"
            >
              {t('ctaDiscover')}
            </Link>
          </div>
        </section>

        <section aria-labelledby="features-heading" className="border-y border-stone-200 bg-white">
          <h2 id="features-heading" className="sr-only">
            {t('featuresHeading')}
          </h2>
          <ul className="max-w-5xl mx-auto grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-stone-200">
            {FEATURES.map(({ key, icon: Icon }) => (
              <li key={key} className="px-6 py-10">
                <Icon className="h-5 w-5 text-orange-700" aria-hidden="true" />
                <h3 className="mt-4 font-epilogue text-lg font-bold text-stone-900">{t(`${key}Title`)}</h3>
                <p className="mt-2 text-sm leading-relaxed text-stone-600">{t(`${key}Body`)}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="max-w-5xl mx-auto px-6 py-20 grid gap-10 md:grid-cols-[1fr_auto] md:items-end">
          <div>
            <h2 className="font-epilogue text-2xl md:text-3xl font-black tracking-tight text-stone-900">
              {t('openTitle')}
            </h2>
            <p className="mt-4 max-w-xl text-stone-600 leading-relaxed">{t('openBody')}</p>
            {SUPPORT_EMAIL && (
              <p className="mt-6 text-sm text-stone-600">
                {t('setupQuestion')}{' '}
                <a
                  href={`mailto:${SUPPORT_EMAIL}`}
                  className="font-semibold text-orange-700 underline-offset-4 hover:underline"
                >
                  {t('setupLink')}
                </a>
              </p>
            )}
          </div>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center rounded-lg border border-stone-900 px-6 py-3 font-epilogue text-sm font-bold text-stone-900 transition-colors hover:bg-stone-900 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
          >
            {t('githubCta')}
          </a>
        </section>
      </main>

      <SiteFooter />
    </div>
  )
}
