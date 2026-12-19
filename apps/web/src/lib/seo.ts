import type { Metadata } from 'next'

import { APP_NAME, SITE_URL } from './siteUrl'

/** Origin used for canonical links, Open Graph URLs and the robots file. */
export const CANONICAL_ORIGIN = SITE_URL

export function absoluteUrl(path: string): string {
  return path === '/' ? CANONICAL_ORIGIN : `${CANONICAL_ORIGIN}${path}`
}

/**
 * Next merges `openGraph` shallowly: a page that sets its own `openGraph`
 * replaces the root layout's whole object, image included. Pages that
 * override `openGraph` must spread this in.
 */
export const DEFAULT_OG_IMAGE = {
  url: '/opengraph-image',
  width: 1200,
  height: 630,
  alt: APP_NAME,
}

/**
 * JSON for a `<script type="application/ld+json">` body.
 *
 * Plain JSON.stringify is not safe there: a string containing `</script>` ends
 * the tag early and whatever follows runs as HTML. Restaurant names, dishes and
 * descriptions are typed by restaurant owners, so escape `<` (and the two line
 * separators JavaScript treats as newlines) as JSON unicode escapes, which
 * parse back to the identical value.
 */
export function jsonLdScript(data: unknown): string {
  return JSON.stringify(data)
    .replace(/</g, '\\u003c')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029')
}

interface PageMetadataInput {
  title: string
  description: string
  /** Site-relative canonical path, e.g. `/discover`. */
  path: string
}

/** Title, description, canonical and matching share tags for a public page. */
export function pageMetadata({ title, description, path }: PageMetadataInput): Metadata {
  const shareTitle = `${title} | ${APP_NAME}`
  return {
    title,
    description,
    alternates: { canonical: path },
    openGraph: {
      type: 'website',
      url: absoluteUrl(path),
      siteName: APP_NAME,
      title: shareTitle,
      description,
      images: [DEFAULT_OG_IMAGE],
    },
    twitter: { card: 'summary_large_image', title: shareTitle, description },
  }
}
