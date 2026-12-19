import { MetadataRoute } from 'next'

import { CANONICAL_ORIGIN } from '@/lib/seo'

/**
 * Only `/health` is disallowed. Private areas rely on `robots: { index: false }`
 * in their layouts instead: a robots.txt Disallow would stop crawlers from ever
 * reading that `noindex`.
 */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: '*',
      allow: '/',
      disallow: ['/health'],
    },
    host: CANONICAL_ORIGIN,
  }
}
