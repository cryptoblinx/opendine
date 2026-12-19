import type { Metadata } from 'next'

/** Client component: see the note in `takeaway/signup/layout.tsx`. */
export const metadata: Metadata = {
  title: 'Try the takeaway demo',
  description: 'Open a demo account with a loaded daily menu, a QR code and a live order panel. No sign-up.',
  alternates: { canonical: '/takeaway/demo' },
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
