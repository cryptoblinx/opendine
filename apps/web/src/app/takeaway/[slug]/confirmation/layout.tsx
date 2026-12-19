import type { Metadata } from 'next'

/**
 * One customer's order receipt, reached with an unguessable `?id=`. It has no
 * search value and must never be indexed — but as a client component it was
 * inheriting the root metadata, which is both indexable and identical to the
 * homepage's.
 */
export const metadata: Metadata = {
  robots: { index: false, follow: false, nocache: true },
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
