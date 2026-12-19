import type { Metadata } from 'next'
import { getTranslations } from 'next-intl/server'

/**
 * A private link from a confirmation email: it carries one booking's token in
 * the fragment. Never worth indexing.
 */
export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('guestCancel')
  return {
    title: t('title'),
    robots: { index: false, follow: false, nocache: true },
  }
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
