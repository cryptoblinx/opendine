import type { Metadata } from 'next'

/** Per-user page, not a public landing surface. Keep it out of the index. */
export const metadata: Metadata = {
  robots: { index: false, follow: false, nocache: true },
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
