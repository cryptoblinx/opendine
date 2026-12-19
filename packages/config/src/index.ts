// ─── API Configuration ─────────────────────────────────────────────────────

/**
 * Base URL for the OpenDine API.
 * Reads from env vars set by Next.js (NEXT_PUBLIC_*) or Expo (EXPO_PUBLIC_*).
 */
export const API_BASE_URL: string =
  (typeof process !== 'undefined' &&
    (process.env['NEXT_PUBLIC_API_URL'] ||
      process.env['EXPO_PUBLIC_API_URL'])) ||
  'http://localhost:8000'

export const API_VERSION = 'v1' as const

/** Full versioned API prefix — use as base for all endpoint paths */
export const API_PREFIX = '' as const // most routes have no /v1 prefix (the agent API lives under /api/v1)

// ─── Feature Flags ─────────────────────────────────────────────────────────

export const FEATURE_FLAGS = {
  /** Waitlist system is live */
  waitlist: true,
  /** Reviews and ratings */
  reviews: true,
  /** Push notifications (Phase 2) */
  push_notifications: false,
  /** SMS notifications (Phase 3) */
  sms_notifications: false,
  /** Online payments via the payment provider */
  online_payments: false,
  /** Multi-restaurant operator view */
  multi_restaurant: false,
} as const

export type FeatureFlag = keyof typeof FEATURE_FLAGS

// ─── Reservation Constants ─────────────────────────────────────────────────

/** Default dining durations in minutes, by party size */
export const RESERVATION_DURATIONS = {
  /** 1–2 guests */
  small: 90,
  /** 3–4 guests */
  medium: 120,
  /** 5+ guests */
  large: 150,
} as const

/** Availability slot interval in minutes */
export const SLOT_INTERVAL_MINUTES = 30

/** How many days ahead guests can book */
export const MAX_ADVANCE_BOOKING_DAYS = 60

/** Minimum hours before a reservation that cancellation is allowed */
export const FREE_CANCELLATION_HOURS = 24

// ─── Pagination Defaults ────────────────────────────────────────────────────

export const DEFAULT_PAGE_SIZE = 20
export const MAX_PAGE_SIZE = 100

// ─── Table Zones ───────────────────────────────────────────────────────────

export const TABLE_ZONES = ['indoor', 'outdoor', 'terrace', 'bar', 'private'] as const
export type TableZone = (typeof TABLE_ZONES)[number]

export const TABLE_ZONE_LABELS: Record<TableZone, string> = {
  indoor: 'Interior',
  outdoor: 'Exterior',
  terrace: 'Terraza',
  bar: 'Barra',
  private: 'Privado',
}

// ─── Status Colors ─────────────────────────────────────────────────────────

export const RESERVATION_STATUS_COLORS = {
  pending: '#ca8a04',
  confirmed: '#16a34a',
  completed: '#2563eb',
  cancelled: '#dc2626',
  no_show: '#6b7280',
} as const

export const RESERVATION_STATUS_LABELS = {
  pending: 'Pendiente',
  confirmed: 'Confirmada',
  completed: 'Completada',
  cancelled: 'Cancelada',
  no_show: 'Sin presentación',
} as const

// ─── Spain Constants ───────────────────────────────────────────────────────

export const SPAIN_TIMEZONE = 'Europe/Madrid'
export const SPAIN_LOCALE = 'es-ES'
export const SPAIN_CURRENCY = 'EUR'
