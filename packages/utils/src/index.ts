import {
  format,
  formatDistanceToNow,
  isToday as dateFnsIsToday,
  isTomorrow as dateFnsIsTomorrow,
  isYesterday,
  parseISO,
  addMinutes,
  differenceInMinutes,
  startOfDay,
  endOfDay,
  isWithinInterval,
} from 'date-fns'
import { es } from 'date-fns/locale'

// ─── Date Helpers ──────────────────────────────────────────────────────────

/**
 * Format a date as a long human-readable string in Spanish.
 * @example formatDate(new Date()) → "lunes, 8 de marzo de 2026"
 */
export function formatDate(date: Date | string): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  return format(d, "EEEE, d 'de' MMMM 'de' yyyy", { locale: es })
}

/**
 * Format a date as a short string.
 * @example formatDateShort(new Date()) → "8 mar"
 */
export function formatDateShort(date: Date | string): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  return format(d, 'd MMM', { locale: es })
}

/**
 * Format a date as YYYY-MM-DD (ISO date string).
 */
export function formatDateISO(date: Date): string {
  return format(date, 'yyyy-MM-dd')
}

/**
 * Format a date with day, month and year for display.
 * @example formatDateMedium(new Date()) → "8 de marzo"
 */
export function formatDateMedium(date: Date | string): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  return format(d, "d 'de' MMMM", { locale: es })
}

/**
 * Get a relative time string.
 * @example formatRelative(date) → "hace 3 horas"
 */
export function formatRelative(date: Date | string): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  return formatDistanceToNow(d, { addSuffix: true, locale: es })
}

export function isToday(date: Date | string): boolean {
  const d = typeof date === 'string' ? parseISO(date) : date
  return dateFnsIsToday(d)
}

export function isTomorrow(date: Date | string): boolean {
  const d = typeof date === 'string' ? parseISO(date) : date
  return dateFnsIsTomorrow(d)
}

export function isYesterdayDate(date: Date | string): boolean {
  const d = typeof date === 'string' ? parseISO(date) : date
  return isYesterday(d)
}

/**
 * Get a friendly day label: "Hoy", "Mañana", "Ayer", or the formatted date.
 */
export function getDayLabel(date: Date | string): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  if (dateFnsIsToday(d)) return 'Hoy'
  if (dateFnsIsTomorrow(d)) return 'Mañana'
  if (isYesterday(d)) return 'Ayer'
  return formatDateShort(d)
}

// ─── Time Helpers ──────────────────────────────────────────────────────────

/**
 * Format a time string "HH:MM:SS" or "HH:MM" to display "HH:MM".
 * @example formatTime("13:30:00") → "13:30"
 */
export function formatTime(time: string): string {
  return time.slice(0, 5)
}

/**
 * Convert minutes from midnight to "HH:MM" string.
 * @example minutesToTime(810) → "13:30"
 */
export function minutesToTime(minutes: number): string {
  const m = ((minutes % 1440) + 1440) % 1440 // handle negatives and overflow
  const h = Math.floor(m / 60)
  const min = m % 60
  return `${String(h).padStart(2, '0')}:${String(min).padStart(2, '0')}`
}

/**
 * Convert "HH:MM" string to minutes from midnight.
 * @example timeToMinutes("13:30") → 810
 */
export function timeToMinutes(time: string): number {
  const [h, m] = time.split(':').map(Number)
  return (h ?? 0) * 60 + (m ?? 0)
}

// ─── Time Slot Generator ───────────────────────────────────────────────────

/**
 * Generate time slots between openAt and closeAt with a given interval.
 * @param openAt - Opening time as "HH:MM"
 * @param closeAt - Closing time as "HH:MM"
 * @param intervalMinutes - Slot interval (default 30)
 * @param lastSlotOffset - Minutes before close to stop generating slots (default 30)
 * @returns Array of "HH:MM" strings
 * @example generateTimeSlots("13:00", "16:00", 30) → ["13:00","13:30","14:00","14:30","15:00","15:30"]
 */
export function generateTimeSlots(
  openAt: string,
  closeAt: string,
  intervalMinutes = 30,
  lastSlotOffset = 30,
): string[] {
  const start = timeToMinutes(openAt)
  let end = timeToMinutes(closeAt)

  // Handle overnight (closes after midnight)
  if (end <= start) end += 1440

  const slots: string[] = []
  for (let t = start; t <= end - lastSlotOffset; t += intervalMinutes) {
    slots.push(minutesToTime(t))
  }
  return slots
}

/**
 * Check if a time slot is within a service period.
 */
export function isTimeInRange(time: string, openAt: string, closeAt: string): boolean {
  const t = timeToMinutes(time)
  const start = timeToMinutes(openAt)
  let end = timeToMinutes(closeAt)
  if (end <= start) end += 1440
  return t >= start && t < end
}

/**
 * Check if two reservation time windows overlap.
 */
export function doTimesOverlap(
  start1: number,
  end1: number,
  start2: number,
  end2: number,
): boolean {
  return start1 < end2 && end1 > start2
}

// ─── Currency & Number Formatters ──────────────────────────────────────────

/**
 * Format a number as Euros.
 * @example formatCurrency(24.5) → "24,50 €"
 */
export function formatCurrency(amount: number, currency = 'EUR'): string {
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
  }).format(amount)
}

/**
 * Format a party size as a Spanish string.
 * @example formatPartySize(2) → "2 personas"
 */
export function formatPartySize(size: number): string {
  return size === 1 ? '1 persona' : `${size} personas`
}

/**
 * Format a duration in minutes as a readable string.
 * @example formatDuration(90) → "1h 30min"
 */
export function formatDuration(minutes: number): string {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `${m}min`
  if (m === 0) return `${h}h`
  return `${h}h ${m}min`
}

/**
 * Format a Spanish phone number.
 * @example formatPhone("+34961234567") → "+34 961 234 567"
 */
export function formatPhone(phone: string): string {
  const digits = phone.replace(/\s/g, '')
  if (digits.startsWith('+34') && digits.length === 12) {
    return `+34 ${digits.slice(3, 6)} ${digits.slice(6, 9)} ${digits.slice(9)}`
  }
  return phone
}

// ─── Reservation Status Helpers ────────────────────────────────────────────

type ReservationStatus = 'pending' | 'confirmed' | 'completed' | 'cancelled' | 'no_show'

const STATUS_COLORS: Record<ReservationStatus, string> = {
  pending: '#ca8a04',
  confirmed: '#16a34a',
  completed: '#2563eb',
  cancelled: '#dc2626',
  no_show: '#6b7280',
}

const STATUS_LABELS: Record<ReservationStatus, string> = {
  pending: 'Pendiente',
  confirmed: 'Confirmada',
  completed: 'Completada',
  cancelled: 'Cancelada',
  no_show: 'Sin presentación',
}

export function getStatusColor(status: ReservationStatus | string): string {
  return STATUS_COLORS[status as ReservationStatus] ?? '#6b7280'
}

export function getStatusLabel(status: ReservationStatus | string): string {
  return STATUS_LABELS[status as ReservationStatus] ?? status
}

// ─── String Helpers ────────────────────────────────────────────────────────

/**
 * Capitalise the first letter of a string.
 */
export function capitalise(str: string): string {
  return str.charAt(0).toUpperCase() + str.slice(1)
}

/**
 * Truncate a string to maxLength characters, appending "…".
 */
export function truncate(str: string, maxLength: number): string {
  return str.length <= maxLength ? str : str.slice(0, maxLength - 1) + '…'
}

/**
 * Convert a string to a URL-friendly slug.
 */
export function slugify(str: string): string {
  return str
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9\s-]/g, '')
    .trim()
    .replace(/\s+/g, '-')
}

// ─── Price Range Helpers ───────────────────────────────────────────────────

const PRICE_LABELS = ['', '€', '€€', '€€€', '€€€€']

export function formatPriceRange(range: number): string {
  return PRICE_LABELS[range] ?? '€€'
}

// ─── Class Name Utility ────────────────────────────────────────────────────

/**
 * Merge class names (lightweight cn utility — no tailwind-merge dependency).
 */
export function cn(...classes: (string | boolean | undefined | null)[]): string {
  return classes.filter(Boolean).join(' ')
}
