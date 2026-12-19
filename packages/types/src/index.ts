// ─── Auth & Users ────────────────────────────────────────────────────────────

export type UserRole = 'diner' | 'restaurant_admin' | 'restaurant_staff' | 'platform_admin'

export interface User {
  id: string
  email: string
  full_name: string
  phone?: string
  phone_verified?: boolean
  role: UserRole
  avatar_url?: string
  preferred_language: 'es' | 'en'
  created_at: string
  updated_at: string
}

export interface AuthTokens {
  access_token: string
  token_type: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  full_name: string
  phone?: string
  role?: UserRole
}

// ─── Restaurants ─────────────────────────────────────────────────────────────

export type PriceRange = 1 | 2 | 3 | 4

/** Which product a restaurant belongs to: table reservations or takeaway ordering. */
export type RestaurantType = 'takeaway' | 'reservations'
export type ApprovalStatus = 'pending' | 'approved' | 'rejected' | 'suspended'
export type CuisineType =
  | 'spanish'
  | 'mediterranean'
  | 'seafood'
  | 'meat'
  | 'tapas'
  | 'modern'
  | 'japanese'
  | 'italian'
  | 'mexican'
  | 'indian'
  | 'french'
  | 'vegetarian'
  | 'fusion'
  | 'other'

export interface RestaurantHours {
  id: string
  restaurant_id: string
  day_of_week: number // 0=Monday, 6=Sunday
  opens_at: string // "HH:MM"
  closes_at: string // "HH:MM"
  is_closed: boolean
}

export interface RestaurantImage {
  id: string
  restaurant_id: string
  url: string
  alt_text?: string
  is_cover: boolean
  display_order: number
}

export interface Restaurant {
  id: string
  slug: string
  name: string
  description?: string
  cuisine_type: CuisineType
  price_range: PriceRange
  address: string
  city: string
  postal_code: string
  country: string
  latitude?: number
  longitude?: number
  phone?: string
  email?: string
  website?: string
  cover_image_url?: string
  images?: RestaurantImage[]
  hours?: RestaurantHours[]
  reservation_policy?: string
  cancellation_policy?: string
  duration_1_2: number
  duration_3_4: number
  duration_5_plus: number
  slot_interval_minutes: number
  approval_status: ApprovalStatus
  restaurant_type: RestaurantType
  is_active: boolean
  whatsapp_enabled?: boolean
  agent_bookings_enabled?: boolean
  // Public: the booking page asks "terrace or inside?" only when this is on,
  // and offers the zones of the restaurant's active tables.
  diner_zone_choice?: boolean
  diner_zones?: string[]
  owner_id: string
  // The business's tax id: optional and free-form. Only the owner's and
  // admins' reads carry it; public reads never do.
  tax_id?: string | null
  timezone?: string
  currency?: string
  default_locale?: string
  // computed
  average_rating?: number
  review_count?: number
  created_at: string
  updated_at: string
}

// What GET /restaurants/{id} and /restaurants/slug/{slug} return. Anyone can
// call them, so the API leaves out the platform's business with the restaurant — who
// owns it, whether it is approved or switched off, which features it has on.
export type PublicRestaurant = Omit<
  Restaurant,
  | 'approval_status'
  | 'is_active'
  | 'whatsapp_enabled'
  | 'agent_bookings_enabled'
  | 'owner_id'
  | 'tax_id'
>

export interface RestaurantCreateRequest {
  name: string
  description?: string
  cuisine_type: CuisineType
  price_range: PriceRange
  address: string
  city: string
  postal_code: string
  // Optional and free-form; the API normalises and validates it.
  tax_id?: string
  country?: string
  latitude?: number
  longitude?: number
  phone?: string
  email?: string
  website?: string
  reservation_policy?: string
  cancellation_policy?: string
}

// ─── Tables ──────────────────────────────────────────────────────────────────

export type TableZone = 'indoor' | 'outdoor' | 'terrace' | 'bar' | 'private' | 'other'

export interface Table {
  id: string
  restaurant_id: string
  name: string
  min_capacity: number
  max_capacity: number
  zone?: TableZone
  pos_x?: number
  pos_y?: number
  is_active: boolean
  is_combinable: boolean
  created_at: string
  updated_at: string
}

export interface TableCreateRequest {
  name: string
  min_capacity: number
  max_capacity: number
  zone?: TableZone
  is_combinable?: boolean
  pos_x?: number
  pos_y?: number
}

// Staff Operations (Phase 1)
export type StaffRole = 'manager' | 'host' | 'server' | 'runner' | 'staff'
export type ShiftStatus = 'scheduled' | 'in_progress' | 'completed' | 'cancelled' | 'no_show'
export type ClockEventType = 'clock_in' | 'clock_out' | 'break_start' | 'break_end'

export interface StaffMember {
  id: string
  restaurant_id: string
  user_id: string
  role: StaffRole
  is_active: boolean
  has_pin: boolean
  created_at: string
  updated_at: string
  user: User
}

export interface StaffMemberCreateRequest {
  email: string
  full_name: string
  phone?: string
  role: StaffRole
}

export interface StaffMemberUpdateRequest {
  full_name?: string
  phone?: string
  role?: StaffRole
  is_active?: boolean
}

export interface StaffShift {
  id: string
  restaurant_id: string
  staff_id: string
  scheduled_start_at: string
  scheduled_end_at: string
  actual_clock_in_at?: string
  actual_clock_out_at?: string
  status: ShiftStatus
  notes?: string
  break_minutes?: number
  overtime_minutes?: number | null
  overtime_type?: 'pay' | 'time_off' | null
  created_by_user_id: string
  created_at: string
  updated_at: string
  staff_member: StaffMember
}

export interface StaffShiftCreateRequest {
  staff_id: string
  scheduled_start_at: string
  scheduled_end_at: string
  notes?: string
}

export interface StaffShiftUpdateRequest {
  scheduled_start_at?: string
  scheduled_end_at?: string
  notes?: string
  status?: ShiftStatus
}

export interface StaffClockActionRequest {
  occurred_at?: string
  note?: string
  source?: string
}

export interface StaffClockEvent {
  id: string
  restaurant_id: string
  staff_id: string
  shift_id?: string
  event_type: ClockEventType
  occurred_at: string
  actor_user_id: string
  source: string
  note?: string
  created_at: string
}

// ─── Reservations ─────────────────────────────────────────────────────────────

export type ReservationStatus =
  | 'pending'
  | 'confirmed'
  | 'cancelled'
  | 'completed'
  | 'no_show'

export type ReservationSource = 'app' | 'web' | 'phone' | 'walk_in' | 'staff' | 'whatsapp' | 'agent'

export interface Reservation {
  id: string
  restaurant_id: string
  user_id: string
  table_id?: string
  party_size: number
  reservation_date: string // "YYYY-MM-DD"
  reservation_start: string // "HH:MM"
  reservation_end: string // "HH:MM"
  status: ReservationStatus
  notes?: string
  special_requests?: string
  source: ReservationSource
  // relations
  restaurant?: Restaurant
  user?: User
  table?: Table
  created_at: string
  updated_at: string
}

export interface ReservationCreateRequest {
  restaurant_id: string
  party_size: number
  reservation_date: string
  reservation_start: string
  source?: ReservationSource
  notes?: string
  special_requests?: string
}

// ─── Availability ─────────────────────────────────────────────────────────────

export interface AvailabilitySlot {
  time: string // "HH:MM"
  available: boolean
  tables_available: number
}

export interface AvailabilityResponse {
  restaurant_id: string
  date: string
  party_size: number
  slots: AvailabilitySlot[]
  suggested_alternatives?: string[]
  /** Zones the diner may pick for this group size; empty unless the restaurant offers the choice. */
  zones?: string[]
}

// ─── Waitlist ─────────────────────────────────────────────────────────────────

export type WaitlistStatus = 'waiting' | 'notified' | 'confirmed' | 'cancelled' | 'expired'

export interface WaitlistEntry {
  id: string
  restaurant_id: string
  user_id: string
  requested_date: string
  requested_time: string
  party_size: number
  status: WaitlistStatus
  notes?: string
  // relations
  restaurant?: Restaurant
  user?: User
  created_at: string
  updated_at: string
}

export interface WaitlistCreateRequest {
  restaurant_id: string
  requested_date: string
  requested_time: string
  party_size: number
  notes?: string
}

// ─── Reviews ─────────────────────────────────────────────────────────────────

export interface Review {
  id: string
  restaurant_id: string
  user_id: string
  reservation_id?: string
  rating: number // 1-5
  comment?: string
  is_visible: boolean
  user?: User
  created_at: string
  updated_at: string
}

export interface ReviewCreateRequest {
  rating: number
  comment?: string
  reservation_id?: string
}

// ─── Pagination ───────────────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
}

export interface PaginationParams {
  page?: number
  size?: number
}

// ─── Analytics ────────────────────────────────────────────────────────────────

export interface RestaurantAnalytics {
  total_reservations: number
  confirmed_reservations: number
  cancelled_reservations: number
  no_show_reservations: number
  occupancy_rate: number
  average_party_size: number
  reservations_by_day: Record<string, number>
  peak_hours: Record<string, number>
}

// ─── Notifications ────────────────────────────────────────────────────────────

export type NotificationType =
  | 'reservation_confirmed'
  | 'reservation_cancelled'
  | 'reservation_reminder'
  | 'waitlist_available'
  | 'review_request'

export interface Notification {
  id: string
  user_id: string
  type: NotificationType
  title: string
  body: string
  data?: Record<string, unknown>
  is_read: boolean
  created_at: string
}

// ─── Labels ───────────────────────────────────────────────────────────────────

export const CUISINE_TYPE_LABELS: Record<CuisineType, { es: string; en: string }> = {
  spanish: { es: 'Española', en: 'Spanish' },
  mediterranean: { es: 'Mediterránea', en: 'Mediterranean' },
  seafood: { es: 'Mariscos', en: 'Seafood' },
  meat: { es: 'Carnes', en: 'Meat' },
  tapas: { es: 'Tapas', en: 'Tapas' },
  modern: { es: 'Cocina Moderna', en: 'Modern' },
  japanese: { es: 'Japonesa', en: 'Japanese' },
  italian: { es: 'Italiana', en: 'Italian' },
  mexican: { es: 'Mexicana', en: 'Mexican' },
  indian: { es: 'India', en: 'Indian' },
  french: { es: 'Francesa', en: 'French' },
  vegetarian: { es: 'Vegetariana', en: 'Vegetarian' },
  fusion: { es: 'Fusión', en: 'Fusion' },
  other: { es: 'Otra', en: 'Other' },
}

// ─── Takeaway ────────────────────────────────────────────

export interface DailyMenuItem {
  id: string
  name: string
  description: string | null
  price: number
  photo_url: string | null
  portions_total: number
  portions_remaining: number
  sort_order: number
}

export interface DailyMenu {
  id: string
  restaurant_id: string
  menu_date: string
  is_active: boolean
  items: DailyMenuItem[]
}

export interface TakeawayOrderItem {
  id: string
  menu_item_id: string
  name: string
  quantity: number
  unit_price: number
}

export interface TakeawayOrder {
  id: string
  order_number: string
  customer_name: string
  customer_phone: string | null
  pickup_time: string | null
  total_price: number
  /** Takeaway orders are paid in person at pickup. */
  payment_status: 'on_pickup' | 'paid'
  status: 'pending' | 'ready' | 'picked_up' | 'cancelled'
  notes: string | null
  created_at: string
  items: TakeawayOrderItem[]
}

export interface TakeawayOrderCheckoutResponse {
  order: TakeawayOrder
  checkout_url: string | null
}

export interface TakeawayOrderCreate {
  menu_id: string
  customer_name: string
  customer_phone?: string
  pickup_time?: string
  notes?: string
  items: { menu_item_id: string; quantity: number }[]
}

// ─── Discovery ────────────────────────────────────────────────────────────────

export interface DiscoveryItem {
  name: string
  price: string   // Decimal serialized as string from backend
  photo_url: string | null
}

export interface DiscoveryRestaurant {
  name: string
  slug: string
  city: string
  neighborhood: string | null
  cover_image_url: string | null
  dish_count: number
  dishes: DiscoveryItem[]
}
