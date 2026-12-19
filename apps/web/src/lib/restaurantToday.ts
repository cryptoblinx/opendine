const formatters = new Map<string, Intl.DateTimeFormat>()

function formatterFor(timeZone: string | undefined): Intl.DateTimeFormat {
  const key = timeZone ?? ''
  let formatter = formatters.get(key)
  if (!formatter) {
    formatter = new Intl.DateTimeFormat('en-US', {
      timeZone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    })
    formatters.set(key, formatter)
  }
  return formatter
}

function safeFormatter(timeZone: string | undefined): Intl.DateTimeFormat {
  if (!timeZone) return formatterFor(undefined)
  try {
    return formatterFor(timeZone)
  } catch {
    // An unknown zone name throws a RangeError: use the browser's own zone.
    return formatterFor(undefined)
  }
}

/**
 * Today's date (YYYY-MM-DD) where the restaurant is, whatever the browser's
 * time zone is. The web equivalent of the API's `restaurant_today()`. Without
 * a usable zone it is the browser's own day.
 */
export function today(timeZone?: string): string {
  const parts = Object.fromEntries(
    safeFormatter(timeZone).formatToParts(new Date()).map(p => [p.type, p.value]),
  )
  return `${parts.year}-${parts.month}-${parts.day}`
}
