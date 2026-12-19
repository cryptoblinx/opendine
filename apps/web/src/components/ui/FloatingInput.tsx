'use client'

import { useState, forwardRef } from 'react'
import { useTranslations } from 'next-intl'
import { cn } from '@/lib/utils'

interface FloatingInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
  showValid?: boolean
}

export const FloatingInput = forwardRef<HTMLInputElement, FloatingInputProps>(
  ({ label, error, showValid, className, value, onChange, onBlur, onFocus, type = 'text', ...props }, ref) => {
    const [focused, setFocused] = useState(false)
    const [dirty, setDirty] = useState(false)
    const [showPw, setShowPw] = useState(false)
    const t = useTranslations('common')

    const actualType = type === 'password' ? (showPw ? 'text' : 'password') : type
    const hasValue = value !== undefined && value !== ''
    const floated = focused || hasValue   // label floats up when focused OR has value
    const showError = error && dirty
    const showCheck = showValid && dirty && !error && hasValue

    return (
      <div className="relative mb-4">
        <input
          ref={ref}
          type={actualType}
          placeholder=""           /* no placeholder — the label IS the placeholder */
          value={value}
          onChange={e => { setDirty(true); onChange?.(e) }}
          onFocus={e => { setFocused(true); onFocus?.(e) }}
          onBlur={e => { setFocused(false); setDirty(true); onBlur?.(e) }}
          className={cn(
            'peer w-full rounded-[12px] border px-3.5 pb-2 pt-[22px] text-[15px] outline-none transition-all duration-200 font-sans',
            showError
              ? 'border-[var(--red)] bg-[var(--paper)] shadow-[0_0_0_3px_color-mix(in_oklab,var(--red)_15%,transparent)]'
              : 'border-[var(--line)] bg-[var(--bg)] focus:border-[var(--accent)] focus:bg-[var(--paper)] focus:shadow-[0_0_0_3px_color-mix(in_oklab,var(--accent)_16%,transparent)]',
            showCheck && !showError
              ? 'border-[var(--green)] bg-[color-mix(in_oklab,var(--green)_4%,var(--paper))]'
              : '',
            className,
          )}
          {...props}
        />

        {/* Floating label */}
        <label
          className="pointer-events-none absolute start-3.5 transition-all duration-150"
          style={
            floated
              ? { top: 7, fontSize: 10.5, fontWeight: 600, letterSpacing: '.02em', color: showError ? 'var(--red)' : focused ? 'var(--accent)' : 'var(--ink-3)' }
              : { top: '50%', transform: 'translateY(-50%)', fontSize: 15, color: 'var(--ink-3)' }
          }
        >
          {label}
        </label>

        {/* Password toggle */}
        {type === 'password' && (
          <button
            type="button"
            tabIndex={-1}
            aria-label={showPw ? t('hidePassword') : t('showPassword')}
            className="absolute end-3 top-1/2 -translate-y-1/2 p-1 text-[var(--ink-3)] transition-colors hover:text-[var(--ink)]"
            onClick={() => setShowPw(p => !p)}
          >
            {showPw ? (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                <path d="M17.9 17.9A10.9 10.9 0 0 1 12 20C7 20 2.7 16.4 1 12c.9-2.2 2.4-4.1 4.3-5.5M9.9 4.2A10.5 10.5 0 0 1 12 4c5 0 9.3 3.6 11 8-1 2.4-2.7 4.5-4.9 5.9"/>
                <path d="m1 1 22 22"/>
              </svg>
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                <ellipse cx="12" cy="12" rx="11" ry="8"/>
                <circle cx="12" cy="12" r="3"/>
              </svg>
            )}
          </button>
        )}

        {/* Valid checkmark */}
        {showCheck && (
          <span className="absolute end-3 top-1/2 -translate-y-1/2">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--green)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="5 12 10 17 19 7"/>
            </svg>
          </span>
        )}

        {showError && (
          <p className="mt-1 text-xs text-[var(--red)]">{error}</p>
        )}
      </div>
    )
  }
)

FloatingInput.displayName = 'FloatingInput'
