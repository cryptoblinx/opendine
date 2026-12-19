import type { Metadata } from 'next'
import { Epilogue, Fraunces, IBM_Plex_Sans_Arabic, Inter, JetBrains_Mono } from 'next/font/google'
import './globals.css'
import { Providers } from '@/components/providers'
import { NextIntlClientProvider } from 'next-intl'
import { getLocale, getMessages, getTranslations } from 'next-intl/server'
import { appLocale, intlLocale } from '@/i18n/locales'
import { CANONICAL_ORIGIN, DEFAULT_OG_IMAGE } from '@/lib/seo'
import { APP_NAME } from '@/lib/siteUrl'

/** Open Graph wants a full `language_TERRITORY` tag, not our bare locale code. */
const OG_LOCALES: Record<string, string> = {
  en: 'en_US',
  es: 'es_ES',
  fr: 'fr_FR',
  it: 'it_IT',
  de: 'de_DE',
  zh: 'zh_CN',
  ar: 'ar_AE',
}

// Loaded only when the document is Arabic (`preload: false` plus the class
// below). Latin text still uses Inter/Epilogue/Fraunces; Arabic glyphs fall
// through those families to this one. See tailwind fontFamily.
const ibmPlexArabic = IBM_Plex_Sans_Arabic({
  subsets: ['arabic'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-arabic',
  display: 'swap',
  preload: false,
})

const epilogue = Epilogue({
  subsets: ['latin'],
  variable: '--font-epilogue',
  display: 'swap',
  weight: ['400', '600', '700', '800', '900'],
})
const fraunces = Fraunces({
  subsets: ['latin'],
  variable: '--font-fraunces',
  display: 'swap',
  axes: ['opsz'],
})
const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
})
const mono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-mono',
  display: 'swap',
  weight: ['400', '500'],
})

// Cookie-driven, so a reader gets a tab title and share card in their language.
export async function generateMetadata(): Promise<Metadata> {
  const locale = appLocale(await getLocale())
  const t = await getTranslations('meta')

  return {
    title: {
      default: t('siteTitle'),
      template: `%s | ${APP_NAME}`,
    },
    description: t('siteDescription'),
    applicationName: APP_NAME,
    openGraph: {
      type: 'website',
      locale: OG_LOCALES[locale] ?? 'en_US',
      url: CANONICAL_ORIGIN,
      siteName: APP_NAME,
      title: t('siteTitle'),
      description: t('siteDescription'),
      images: [DEFAULT_OG_IMAGE],
    },
    twitter: {
      card: 'summary_large_image',
      title: t('siteTitle'),
      description: t('siteDescription'),
    },
    // NO `alternates` here. Metadata cascades, so a canonical on the root
    // layout is inherited by every child route and marks them all as
    // duplicates of the homepage. Canonicals belong on individual pages only.
    robots: { index: true, follow: true },
    metadataBase: new URL(CANONICAL_ORIGIN),
  }
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const locale = appLocale(await getLocale())
  const messages = await getMessages()
  const dir = locale === 'ar' ? 'rtl' : 'ltr'

  return (
    <html
      lang={locale}
      dir={dir}
      className={locale === 'ar' ? ibmPlexArabic.variable : undefined}
      suppressHydrationWarning
    >
      <body className={`${epilogue.variable} ${fraunces.variable} ${inter.variable} ${mono.variable} font-sans antialiased`}>
        <NextIntlClientProvider locale={intlLocale(locale)} messages={messages}>
          <Providers>{children}</Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  )
}
