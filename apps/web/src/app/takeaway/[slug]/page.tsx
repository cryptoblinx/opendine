import type { Metadata } from 'next'

import { getPublicMenu, getRestaurantBySlug } from '@/lib/publicApi'
import { absoluteUrl, DEFAULT_OG_IMAGE, jsonLdScript } from '@/lib/seo'
import StorefrontContent from './StorefrontContent'

type Props = { params: Promise<{ slug: string }> }

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params
  const restaurant = await getRestaurantBySlug(slug)

  if (!restaurant) {
    return { title: "Today's menu", alternates: { canonical: `/takeaway/${slug}` } }
  }

  const place = [restaurant.neighborhood, restaurant.city].filter(Boolean).join(', ')
  const menu = await getPublicMenu(slug)
  const dishes = menu?.items?.slice(0, 4).map((i) => i.name).join(' · ')

  return {
    title: {
      absolute: place
        ? `${restaurant.name}: today's takeaway menu in ${place}`
        : `${restaurant.name}: today's takeaway menu`,
    },
    description:
      dishes ||
      restaurant.description ||
      `See today's menu at ${restaurant.name} and order for pickup.`,
    alternates: { canonical: `/takeaway/${slug}` },
    openGraph: {
      type: 'website',
      title: `${restaurant.name}: today's menu`,
      description: dishes || `Order for pickup at ${restaurant.name}.`,
      url: absoluteUrl(`/takeaway/${slug}`),
      images: [DEFAULT_OG_IMAGE],
    },
  }
}

export default async function TakeawayStorefrontPage({ params }: Props) {
  const { slug } = await params

  // Fetched server-side so the menu is in the HTML. These pages are the public
  // storefront every customer bar gets; rendering them client-only left them
  // with no indexable content at all.
  const [restaurant, menu] = await Promise.all([getRestaurantBySlug(slug), getPublicMenu(slug)])

  const jsonLd =
    restaurant && menu
      ? {
          '@context': 'https://schema.org',
          '@type': 'Restaurant',
          name: restaurant.name,
          url: absoluteUrl(`/takeaway/${slug}`),
          address: {
            '@type': 'PostalAddress',
            addressLocality: restaurant.city || undefined,
          },
          hasMenu: {
            '@type': 'Menu',
            name: `Menu ${menu.menu_date}`,
            hasMenuSection: {
              '@type': 'MenuSection',
              hasMenuItem: menu.items.map((item) => ({
                '@type': 'MenuItem',
                name: item.name,
                description: item.description || undefined,
                offers: {
                  '@type': 'Offer',
                  price: String(item.price),
                  ...(restaurant.currency ? { priceCurrency: restaurant.currency } : {}),
                },
              })),
            },
          },
        }
      : null

  return (
    <>
      {jsonLd && (
        <script
          type="application/ld+json"
          // Names and dishes are typed by the bar owner: never plain stringify.
          dangerouslySetInnerHTML={{ __html: jsonLdScript(jsonLd) }}
        />
      )}
      <StorefrontContent initialMenu={menu} currency={restaurant?.currency} />
    </>
  )
}
