'use client'

import Link from 'next/link'
import { useTranslations } from 'next-intl'
import { Wordmark } from '@/components/layout/Wordmark'
import { GITHUB_URL, PRIVACY_URL, TERMS_URL } from '@/lib/siteUrl'

const linkClass = 'text-stone-500 text-sm hover:text-orange-600 transition-colors'

export function SiteFooter() {
  const t = useTranslations('site')

  return (
    <footer className="bg-stone-50 border-t border-stone-200 pt-12 pb-8">
      <div className="max-w-7xl mx-auto px-6 lg:px-8 flex flex-col gap-8 md:flex-row md:items-start md:justify-between">
        <div className="max-w-xs">
          <Wordmark />
          <p className="mt-3 text-stone-500 text-sm leading-relaxed">{t('footerTagline')}</p>
        </div>

        <nav aria-label={t('footerNavLabel')} className="flex flex-wrap gap-x-8 gap-y-3">
          <Link href="/discover" className={linkClass}>
            {t('navDiscover')}
          </Link>
          <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className={linkClass}>
            {t('navGithub')}
          </a>
          {PRIVACY_URL && (
            <a href={PRIVACY_URL} className={linkClass}>
              {t('footerPrivacy')}
            </a>
          )}
          {TERMS_URL && (
            <a href={TERMS_URL} className={linkClass}>
              {t('footerTerms')}
            </a>
          )}
        </nav>
      </div>
      <p className="max-w-7xl mx-auto px-6 lg:px-8 mt-10 text-stone-400 text-xs">{t('footerLicense')}</p>
    </footer>
  )
}
