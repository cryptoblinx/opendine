import type { Metadata } from 'next'

/** Sign-in and account-recovery screens: never index. */
export const metadata: Metadata = {
  robots: { index: false, follow: false, nocache: true },
}

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="min-h-screen"
      style={{ background: 'var(--night)' }}
    >
      {children}
    </div>
  )
}
