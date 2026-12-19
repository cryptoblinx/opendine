export type HostService = 'all' | 'lunch' | 'dinner'
export type SlotState = 'available' | 'limited' | 'full' | 'closed'
export type TableBoardState = 'free' | 'reserved' | 'session_open' | 'session_blocked' | 'inactive'

export interface HostBoardServiceWindow {
  key: 'lunch' | 'dinner'
  label: string
  start: string
  end: string
}

export interface HostBoardSlot {
  time: string
  state: SlotState
  available_tables: number
  total_tables: number
  blocked_tables: number
  blocked_by_reservations: number
  blocked_by_sessions: number
  reservation_count: number
  reason?: string | null
}

export interface HostBoardTableSummary {
  id: string
  name: string
  min_capacity: number
  max_capacity: number
  zone?: string | null
  is_active: boolean
  current_state: TableBoardState
  next_reservation_time?: string | null
  assigned_server_id?: string | null
  assigned_server?: string | null
  assignment_service?: HostService | null
  assignment_source?: 'auto' | 'manual' | null
}

export interface HostBoardReservationSummary {
  id: string
  table_id?: string | null
  reservation_start: string
  reservation_end: string
  party_size: number
  status: string
  source: string
  guest_name?: string | null
  guest_phone?: string | null
  notes?: string | null
  /** The zone the diner asked for (terrace, inside...), when the restaurant lets them choose. */
  requested_zone?: string | null
}

export interface HostBoardSessionSummary {
  id: string
  table_id: string
  reservation_id?: string | null
  session_start: string
  session_end?: string | null
  status: string
}

export interface HostBoardDataResponse {
  restaurant_id: string
  date: string
  service: HostService
  slot_interval_minutes: number
  party_size_filter?: number | null
  zone_filter?: string | null
  services: HostBoardServiceWindow[]
  sections: string[]
  slots: HostBoardSlot[]
  tables: HostBoardTableSummary[]
  reservations: HostBoardReservationSummary[]
  sessions: HostBoardSessionSummary[]
  waitlist_count: number
  auto_assign_available?: boolean
}

export interface HostBoardRecommendedTable {
  id: string
  name: string
  min_capacity: number
  max_capacity: number
  zone?: string | null
}

export interface HostBoardBlockedTableReason {
  table_id: string
  table_name: string
  reason: string
  reservation_id?: string | null
  session_id?: string | null
}

export interface HostBoardInspectionResponse {
  restaurant_id: string
  date: string
  time: string
  party_size: number
  zone_filter?: string | null
  is_available: boolean
  slot_state: SlotState
  reason?: string | null
  recommended_tables: HostBoardRecommendedTable[]
  alternative_times: string[]
  blocked_tables: HostBoardBlockedTableReason[]
}

export interface HostBoardMovePayload {
  reservation_date: string
  reservation_start: string
  party_size?: number
  table_id?: string
}

export interface HostBoardAssignmentRead {
  id: string
  restaurant_id: string
  table_id: string
  table_name: string
  staff_id: string
  staff_name: string
  assignment_date: string
  service: HostService
  created_at: string
  updated_at: string
}
