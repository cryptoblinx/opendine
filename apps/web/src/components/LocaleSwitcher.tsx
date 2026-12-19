'use client'

import { useRef, useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useLocale } from 'next-intl'
import { appLocale, LOCALE_OPTIONS } from '@/i18n/locales'

const LOCALES = LOCALE_OPTIONS

function Flag({ iso, label }: { iso: string; label: string }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={`https://flagcdn.com/${iso}.svg`}
      width={20}
      height={15}
      alt={label}
      className="rounded-[2px] object-cover flex-none"
    />
  )
}

type Variant = 'light' | 'dark'

export function LocaleSwitcher({ variant = 'light' }: { variant?: Variant }) {
  const locale = appLocale(useLocale())
  const router = useRouter()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  // Close when clicking outside
  useEffect(() => {
    function handler(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  function switchLocale(code: string) {
    document.cookie = `locale=${code}; path=/; max-age=31536000; SameSite=Lax`
    setOpen(false)
    router.refresh()
  }

  const current = LOCALES.find(l => l.code === locale) ?? LOCALES[0]
  const isLight = variant === 'light'

  return (
    <div ref={ref} className="relative">
      {/* Trigger */}
      <button
        onClick={() => setOpen(o => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className={
          isLight
            ? 'flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-stone-600 hover:text-stone-900 hover:bg-stone-100 transition-colors'
            : 'flex items-center gap-1.5 rounded-[8px] h-8 px-2.5 text-[13px] font-medium transition-colors'
        }
        style={
          !isLight
            ? { color: 'var(--ink-3)', background: open ? 'var(--line-2)' : '' }
            : {}
        }
        onMouseEnter={
          !isLight ? e => { (e.currentTarget as HTMLElement).style.background = 'var(--line-2)' } : undefined
        }
        onMouseLeave={
          !isLight ? e => { if (!open) (e.currentTarget as HTMLElement).style.background = '' } : undefined
        }
      >
        <Flag iso={current.iso} label={current.label} />
        <span>{current.label}</span>
        <svg
          viewBox="0 0 12 12"
          fill="none"
          className={`w-3 h-3 flex-none transition-transform ${open ? 'rotate-180' : ''}`}
          aria-hidden="true"
        >
          <path
            d="M2 4l4 4 4-4"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>

      {/* Dropdown */}
      {open && (
        <div
          role="listbox"
          className={
            isLight
              ? 'absolute end-0 top-full mt-1 w-36 bg-white rounded-xl border border-stone-200 shadow-lg overflow-hidden z-50'
              : 'absolute end-0 top-full mt-1 w-36 rounded-xl border overflow-hidden z-50'
          }
          style={
            !isLight
              ? {
                  background: 'var(--paper)',
                  borderColor: 'var(--line-2)',
                  boxShadow: '0 8px 24px -6px rgba(0,0,0,.3)',
                }
              : {}
          }
        >
          {LOCALES.map(l => {
            const active = l.code === locale
            return (
              <button
                key={l.code}
                role="option"
                aria-selected={active}
                onClick={() => switchLocale(l.code)}
                className={[
                  'w-full flex items-center gap-2.5 px-3 py-2 text-sm text-start transition-colors',
                  isLight
                    ? active
                      ? 'bg-orange-50 text-orange-600 font-semibold'
                      : 'text-stone-700 hover:bg-stone-50'
                    : active
                    ? 'font-semibold'
                    : '',
                ].join(' ')}
                style={
                  !isLight
                    ? {
                        color: active ? 'var(--accent)' : 'var(--ink-2)',
                        background: active
                          ? 'color-mix(in oklab, var(--accent) 10%, transparent)'
                          : '',
                      }
                    : {}
                }
                onMouseEnter={
                  !isLight && !active
                    ? e => { (e.currentTarget as HTMLElement).style.background = 'var(--line-2)' }
                    : undefined
                }
                onMouseLeave={
                  !isLight && !active
                    ? e => { (e.currentTarget as HTMLElement).style.background = '' }
                    : undefined
                }
              >
                <Flag iso={l.iso} label={l.label} />
                <span className="flex-1">{l.label}</span>
                {active && (
                  <svg
                    viewBox="0 0 14 14"
                    fill="none"
                    className="w-3.5 h-3.5 flex-none"
                    aria-hidden="true"
                    style={isLight ? { color: '#ea580c' } : { color: 'var(--accent)' }}
                  >
                    <path
                      d="M2.5 7l3 3L11.5 4"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                )}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
