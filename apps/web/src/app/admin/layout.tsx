import type { Metadata } from 'next'

import LayoutShell from './LayoutShell'

/**
 * Private area. robots.txt stops crawling, but it does not stop a URL being
 * indexed when discovered elsewhere — this header does. Admin console.
 */
export const metadata: Metadata = {
  robots: { index: false, follow: false, nocache: true },
}

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <LayoutShell>{children}</LayoutShell>
}
