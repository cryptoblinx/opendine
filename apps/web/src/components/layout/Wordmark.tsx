import { APP_NAME } from '@/lib/siteUrl'

/**
 * The product mark: a plate seen from above inside a rounded square. Drawn,
 * not an image, so it scales and recolours with the surrounding text.
 */
export function LogoMark({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="8" fill="var(--accent)" />
      <circle cx="16" cy="16" r="9" fill="none" stroke="#fff" strokeWidth="2.5" />
      <circle cx="16" cy="16" r="4" fill="#fff" />
    </svg>
  )
}

export function Wordmark({ tone = 'dark' }: { tone?: 'dark' | 'light' }) {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark />
      <span
        className={`font-epilogue text-xl font-black tracking-tight ${tone === 'dark' ? 'text-stone-900' : 'text-white'}`}
      >
        {APP_NAME}
      </span>
    </span>
  )
}
