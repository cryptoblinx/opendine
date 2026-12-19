'use client'

import Link from 'next/link'
import { useState } from 'react'
import { useTranslations } from 'next-intl'
import { Menu, X } from 'lucide-react'
import { LocaleSwitcher } from '@/components/LocaleSwitcher'
import { Wordmark } from '@/components/layout/Wordmark'
import { GITHUB_URL } from '@/lib/siteUrl'

/** Public pages that have a nav item. Pages without one pass nothing. */
type ActivePage = 'discover'

const activeClass = 'font-epilogue text-sm font-semibold text-orange-600 border-b-2 border-orange-500 pb-1'
const inactiveClass = 'font-epilogue text-sm font-medium text-stone-500 hover:text-stone-900 transition-colors'

export function SiteNav({ activePage }: { activePage?: ActivePage }) {
  const t = useTranslations('site')
  const [open, setOpen] = useState(false)

  return (
    <header className="fixed top-0 w-full z-50 bg-white/90 glass-nav border-b border-stone-200/60 shadow-sm h-20">
      <nav className="max-w-7xl mx-auto px-6 lg:px-8 flex justify-between items-center h-full">
        <Link href="/" aria-label={t('homeLabel')}>
          <Wordmark />
        </Link>

        <div className="hidden md:flex items-center gap-8">
          <Link href="/discover" className={activePage === 'discover' ? activeClass : inactiveClass}>
            {t('navDiscover')}
          </Link>
          <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className={inactiveClass}>
            {t('navGithub')}
          </a>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className="hidden sm:block font-epilogue text-sm font-medium text-stone-600 hover:text-stone-900 transition-colors"
          >
            {t('navLogin')}
          </Link>
          <LocaleSwitcher variant="light" />
          <Link
            href="/register"
            className="hidden sm:block bg-stone-900 text-white px-5 py-2.5 rounded-lg font-epilogue text-sm font-bold hover:bg-stone-700 active:scale-95 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
          >
            {t('navSignup')}
          </Link>
          <button
            className="md:hidden p-2 rounded-lg hover:bg-stone-100"
            onClick={() => setOpen(!open)}
            aria-label={t('navMenuLabel')}
            aria-expanded={open}
          >
            {open ? <X className="w-5 h-5 text-stone-700" /> : <Menu className="w-5 h-5 text-stone-700" />}
          </button>
        </div>
      </nav>

      {open && (
        <div className="md:hidden bg-white border-t border-stone-100 px-6 py-4 flex flex-col gap-4">
          <Link href="/discover" className="font-epilogue text-sm text-stone-600">
            {t('navDiscover')}
          </Link>
          <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className="font-epilogue text-sm text-stone-600">
            {t('navGithub')}
          </a>
          <Link href="/login" className="font-epilogue text-sm text-stone-600">
            {t('navLogin')}
          </Link>
          <Link href="/register" className="font-epilogue text-sm text-stone-600">
            {t('navSignup')}
          </Link>
        </div>
      )}
    </header>
  )
}
