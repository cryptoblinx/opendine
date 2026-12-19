import type { Metadata } from 'next'

import { getRestaurantBySlug } from '@/lib/publicApi'
import { absoluteUrl, DEFAULT_OG_IMAGE } from '@/lib/seo'

type Props = { params: Promise<{ slug: string }> }

/**
 * The public booking widget for one restaurant. `page.tsx` is a client
 * component and could not declare metadata, so every `/book/{slug}` served the
 * root title, the root description and no canonical — a duplicate set of the
 * homepage, one per customer bar.
 *
 * `getRestaurantBySlug` fails soft (see `lib/publicApi.ts`), so the fallback
 * below still carries a distinct title and the correct canonical rather than
 * falling back through to the root's.
 */
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params
  const restaurant = await getRestaurantBySlug(slug)
  const canonical = `/book/${slug}`

  if (!restaurant) {
    return { title: 'Book a table', alternates: { canonical } }
  }

  const place = [restaurant.neighborhood, restaurant.city].filter(Boolean).join(', ')

  return {
    title: {
      absolute: place
        ? `Book a table at ${restaurant.name}, ${place}`
        : `Book a table at ${restaurant.name}`,
    },
    description:
      restaurant.description ||
      `Book your table at ${restaurant.name} in seconds, with instant confirmation.`,
    alternates: { canonical },
    openGraph: {
      type: 'website',
      title: `Book at ${restaurant.name}`,
      description: `Choose the day, time and party size at ${restaurant.name}.`,
      url: absoluteUrl(canonical),
      images: [DEFAULT_OG_IMAGE],
    },
  }
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
