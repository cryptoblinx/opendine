import type { MetadataRoute } from 'next'

import { APP_NAME } from '@/lib/siteUrl'

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: `${APP_NAME}: reservations and takeaway for restaurants`,
    short_name: APP_NAME,
    description: 'Open-source reservations, takeaway ordering and staff tools for restaurants.',
    lang: 'en',
    start_url: '/',
    display: 'standalone',
    background_color: '#ffffff',
    theme_color: '#d4501a',
    icons: [
      {
        src: '/icon.svg',
        sizes: 'any',
        type: 'image/svg+xml',
        purpose: 'any',
      },
    ],
  }
}
