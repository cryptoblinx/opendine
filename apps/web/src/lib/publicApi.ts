import type { DailyMenu, DiscoveryRestaurant } from '@opendine/types'

/**
 * Server-side fetchers for the public, unauthenticated endpoints.
 *
 * These exist so `/discover` and `/takeaway/[slug]` can render their content on
 * the server. Fetching them client-side meant the served HTML contained no
 * restaurant names, dishes or prices — invisible to any crawler that does not
 * execute JavaScript, which includes most AI crawlers.
 *
 * Every call fails soft: a public marketing page must still render its shell,
 * nav and footer if the API is unreachable, never a 500.
 */
// API_INTERNAL_URL lets the server reach the API by another address than the
// browser does (inside Docker Compose: http://api:8000). Read at runtime.
const API_URL =
  process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

/** Seconds before a cached response is refetched. Menus change daily. */
const REVALIDATE_SECONDS = 300

async function getPublic<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${API_URL}${path}`, {
      next: { revalidate: REVALIDATE_SECONDS },
      headers: { Accept: 'application/json' },
    })
    if (!res.ok) return null
    return (await res.json()) as T
  } catch {
    return null
  }
}

export function getDiscovery(): Promise<DiscoveryRestaurant[] | null> {
  return getPublic<DiscoveryRestaurant[]>('/api/v1/discovery')
}

export function getPublicMenu(slug: string): Promise<DailyMenu | null> {
  return getPublic<DailyMenu>(`/api/v1/daily-menu/public/${encodeURIComponent(slug)}`)
}

export function getRestaurantBySlug(slug: string) {
  return getPublic<{
    id: string
    slug: string
    name: string
    description?: string | null
    city?: string | null
    neighborhood?: string | null
    address?: string | null
    currency?: string | null
  }>(`/restaurants/slug/${encodeURIComponent(slug)}`)
}
