/**
 * What the diner's ticket page (/takeaway/[slug]/confirmation) should show.
 *
 * The page used to read only `payment_status`, so once the order was placed it
 * never changed: the bar tapping "Listo" told the diner nothing, and they could
 * only guess when to walk over. It now follows the ORDER status too, polling
 * until the order reaches a state the diner has to act on.
 */

export type TicketState =
  | 'loading'
  | 'preparing'
  | 'ready'
  | 'picked_up'
  | 'cancelled'
  /** Legacy online-payment orders only (removed 2026-09-22). */
  | 'payment_pending'
  | 'payment_failed'

export interface TicketOrder {
  status: string
  payment_status: string
}

export function ticketState(order: TicketOrder | undefined): TicketState {
  if (!order) return 'loading'
  if (order.payment_status === 'failed') return 'payment_failed'
  if (order.status === 'cancelled') return 'cancelled'
  if (order.status === 'picked_up') return 'picked_up'
  if (order.status === 'ready') return 'ready'
  if (order.payment_status === 'pending') return 'payment_pending'
  return 'preparing'
}

/** How often to re-check, in ms, or `false` once nothing more can happen that the diner needs. */
export const PREPARING_POLL_MS = 10_000
export const PAYMENT_POLL_MS = 3_000

export function ticketPollInterval(state: TicketState): number | false {
  switch (state) {
    case 'loading':
    case 'preparing':
      return PREPARING_POLL_MS
    case 'payment_pending':
      return PAYMENT_POLL_MS
    case 'ready':
    case 'picked_up':
    case 'cancelled':
    case 'payment_failed':
      return false
  }
}
