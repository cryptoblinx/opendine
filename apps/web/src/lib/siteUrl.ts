/**
 * Deployment settings that reach the browser. Every public URL the app builds
 * (booking widget embeds, storefront QR codes, canonical links) starts from
 * NEXT_PUBLIC_SITE_URL, so a self-hosted install only sets it once.
 */

/** Product name shown in the UI, metadata and manifest. */
export const APP_NAME = 'OpenDine'

/** Source code of the project. */
export const GITHUB_URL = 'https://github.com/cryptoblinx/opendine'

function trimTrailingSlash(value: string): string {
  return value.endsWith('/') ? value.slice(0, -1) : value
}

/**
 * Public origin of this web app. Falls back to localhost so a fresh checkout
 * works without configuration; set NEXT_PUBLIC_SITE_URL in production.
 */
export const SITE_URL = trimTrailingSlash(process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3002')

/** Optional support address shown on the landing page. Empty means hidden. */
export const SUPPORT_EMAIL = (process.env.NEXT_PUBLIC_SUPPORT_EMAIL ?? '').trim()

/**
 * Optional privacy policy and terms the operator publishes themselves. The
 * project ships no legal text: each install writes its own. When unset, the
 * booking widget asks for consent without a link.
 */
export const PRIVACY_URL = (process.env.NEXT_PUBLIC_PRIVACY_URL ?? '').trim() || null
export const TERMS_URL = (process.env.NEXT_PUBLIC_TERMS_URL ?? '').trim() || null

/** Absolute URL of a restaurant's public booking widget. */
export function bookingUrl(slug: string): string {
  return `${SITE_URL}/book/${slug}`
}

/** Absolute URL of a restaurant's public takeaway storefront. */
export function storefrontUrl(slug: string): string {
  return `${SITE_URL}/takeaway/${slug}`
}
