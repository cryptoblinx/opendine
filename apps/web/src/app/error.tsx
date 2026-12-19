'use client'

import { useEffect } from 'react'
import Link from 'next/link'

import { SUPPORT_EMAIL } from '@/lib/siteUrl'

/**
 * Route-level error boundary. Without one, an unhandled render error showed
 * Next's raw error screen with no navigation and no way back.
 *
 * Deliberately does not use next-intl: if the failure came from the i18n layer,
 * a translated error page would fail too. English is the default locale.
 */
export default function GlobalRouteError({
  error,
  reset,
}: {
  error: Error & { digest?: string }
  reset: () => void
}) {
  useEffect(() => {
    console.error('Unhandled route error:', error)
  }, [error])

  return (
    <div className="min-h-screen flex items-center bg-[#F9F5F0]">
      <div className="max-w-2xl mx-auto px-6 py-24">
        <p className="font-epilogue text-xs font-semibold text-stone-400 tracking-widest uppercase mb-4">
          Error
        </p>
        <h1 className="font-epilogue text-4xl md:text-5xl font-black text-stone-900 mb-4 leading-tight">
          Something went wrong on this page
        </h1>
        <p className="text-stone-500 leading-relaxed mb-10">
          We couldn&apos;t load the content. You can try again or go back to the home page.
          {SUPPORT_EMAIL && (
            <>
              {' '}If it keeps happening, write to{' '}
              <a href={`mailto:${SUPPORT_EMAIL}`} className="text-orange-600 hover:text-orange-700 underline">
                {SUPPORT_EMAIL}
              </a>
              .
            </>
          )}
        </p>

        <div className="flex flex-wrap gap-4">
          <button
            onClick={reset}
            className="inline-flex min-h-[44px] items-center rounded-full bg-orange-500 px-6 font-bold text-white transition-colors hover:bg-orange-600"
          >
            Try again
          </button>
          <Link
            href="/"
            className="inline-flex min-h-[44px] items-center rounded-full border border-stone-300 px-6 font-medium text-stone-600 transition-colors hover:text-stone-900"
          >
            Back to home
          </Link>
        </div>

        {error.digest && (
          <p className="mt-10 font-mono text-xs text-stone-400">Ref: {error.digest}</p>
        )}
      </div>
    </div>
  )
}
