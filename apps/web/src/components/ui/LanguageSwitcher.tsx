'use client'

import { useRouter } from 'next/navigation'
import { useLocale } from 'next-intl'
import { useState, useRef, useEffect } from 'react'
import { appLocale, LOCALE_OPTIONS } from '@/i18n/locales'

const LOCALES = LOCALE_OPTIONS

export function LanguageSwitcher() {
  const router = useRouter()
  const locale = appLocale(useLocale())
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  function setLocale(next: string) {
    document.cookie = `locale=${next}; path=/; max-age=31536000; SameSite=Lax`
    setOpen(false)
    router.refresh()
  }

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onClickOutside)
    return () => document.removeEventListener('mousedown', onClickOutside)
  }, [])

  const current = LOCALES.find(l => l.code === locale) ?? LOCALES[0]

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-1 rounded-md border border-stone-200 px-2 py-0.5 text-xs font-medium text-stone-500 transition-colors hover:text-stone-900"
      >
        {current.label}
        <svg width="10" height="10" viewBox="0 0 10 10" fill="currentColor" className="opacity-50">
          <path d="M5 6.5L1.5 3h7L5 6.5z" />
        </svg>
      </button>

      {open && (
        <div
          className="absolute bottom-full mb-1 end-0 z-50 min-w-[148px] overflow-hidden rounded-lg border border-stone-200 bg-white shadow-md"
        >
          {LOCALES.map(l => (
            <button
              key={l.code}
              onClick={() => setLocale(l.code)}
              className={`flex w-full items-center gap-2.5 px-3 py-2 text-start text-[12.5px] transition-colors hover:bg-stone-50 ${
                l.code === locale ? 'font-semibold text-stone-900' : 'text-stone-600'
              }`}
            >
              <span className="w-5 font-mono text-[11px] text-stone-400">{l.label}</span>
              {l.name}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
