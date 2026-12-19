import type { Metadata } from 'next'

/**
 * `page.tsx` here is a client component, so it cannot export `metadata`. A
 * sibling layout is the only place a client route can declare its own title
 * and canonical.
 */
export const metadata: Metadata = {
  title: 'Create your takeaway account',
  description: 'Sign up your bar or eatery and start taking takeaway orders for pickup.',
  alternates: { canonical: '/takeaway/signup' },
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
