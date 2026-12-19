import Link from 'next/link'
import type { Metadata } from 'next'
import { getTranslations } from 'next-intl/server'

import { SiteNav } from '@/components/layout/SiteNav'
import { SiteFooter } from '@/components/layout/SiteFooter'

export const metadata: Metadata = {
  title: '404',
  robots: { index: false, follow: true },
}

export default async function NotFound() {
  const t = await getTranslations('notFound')

  const links = [
    { href: '/', label: t('linkHome') },
    { href: '/discover', label: t('linkDiscover') },
    { href: '/login', label: t('linkLogin') },
  ]

  return (
    <div className="min-h-screen flex flex-col bg-[#F9F5F0]">
      <SiteNav />

      <main className="flex-1 flex items-center">
        <div className="max-w-2xl mx-auto px-6 py-24 lg:py-32">
          <p className="font-epilogue text-xs font-semibold text-stone-400 tracking-widest uppercase mb-4">404</p>
          <h1 className="font-epilogue text-4xl md:text-5xl font-black text-stone-900 mb-4 leading-tight">
            {t('title')}
          </h1>
          <p className="text-stone-500 leading-relaxed mb-10">{t('body')}</p>

          <ul className="flex flex-wrap gap-x-8 gap-y-3">
            {links.map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  className="inline-flex min-h-[44px] items-center font-semibold text-orange-600 hover:text-orange-700 transition-colors"
                >
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </main>

      <SiteFooter />
    </div>
  )
}
