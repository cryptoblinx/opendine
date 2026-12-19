import type { MessageLocale } from './locales'

type Messages = { [key: string]: string | Messages }

/** The message catalog for a locale. */
export async function loadMessages(locale: MessageLocale): Promise<Messages> {
  return (await import(`../../messages/${locale}.json`)).default as Messages
}
