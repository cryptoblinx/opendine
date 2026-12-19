import type { Metadata } from 'next'
import { getTranslations } from 'next-intl/server'

import type { DiscoveryRestaurant } from '@opendine/types'

import { getDiscovery } from '@/lib/publicApi'
import { absoluteUrl, jsonLdScript, pageMetadata } from '@/lib/seo'
import DiscoverContent from './DiscoverContent'

/** The bars listed today, each pointing at its own storefront. */
function listingJsonLd(restaurants: DiscoveryRestaurant[]) {
  return {
    '@context': 'https://schema.org',
    '@type': 'CollectionPage',
    url: absoluteUrl('/discover'),
    mainEntity: {
      '@type': 'ItemList',
      numberOfItems: restaurants.length,
      itemListElement: restaurants.map((restaurant, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: restaurant.name,
        url: absoluteUrl(`/takeaway/${restaurant.slug}`),
      })),
    },
  }
}

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('meta')

  return pageMetadata({
    title: t('discoverTitle'),
    description: t('discoverDescription'),
    path: '/discover',
  })
}

export default async function DiscoverPage() {
  // Fetched here, not in the browser, so the bar names, dishes and prices are
  // in the served HTML rather than appearing only after hydration.
  const restaurants = (await getDiscovery()) ?? []

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: jsonLdScript(listingJsonLd(restaurants)) }}
      />
      <DiscoverContent restaurants={restaurants} />
    </>
  )
}
