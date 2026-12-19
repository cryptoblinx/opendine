import { describe, expect, it } from 'vitest'

import { PREPARING_POLL_MS, ticketPollInterval, ticketState } from './ticketState'

const order = (status: string, payment_status = 'on_pickup') => ({ status, payment_status })

describe('ticketState', () => {
  it('shows the order as ready once the bar taps Listo', () => {
    expect(ticketState(order('ready'))).toBe('ready')
  })

  it('shows a placed pay-at-the-bar order as being prepared', () => {
    expect(ticketState(order('pending'))).toBe('preparing')
  })

  it('reports collected and cancelled orders', () => {
    expect(ticketState(order('picked_up'))).toBe('picked_up')
    expect(ticketState(order('cancelled'))).toBe('cancelled')
  })

  it('keeps legacy online-payment states', () => {
    expect(ticketState(order('pending', 'pending'))).toBe('payment_pending')
    expect(ticketState(order('cancelled', 'failed'))).toBe('payment_failed')
  })

  it('is loading until the order arrives', () => {
    expect(ticketState(undefined)).toBe('loading')
  })
})

describe('ticketPollInterval', () => {
  it('keeps checking while the food is being prepared', () => {
    // The bug: polling used to stop as soon as payment was settled, which for
    // a pay-at-the-bar order is immediately, so "Listo" never reached the diner.
    expect(ticketPollInterval('preparing')).toBe(PREPARING_POLL_MS)
  })

  it('stops once there is nothing left for the diner to wait for', () => {
    expect(ticketPollInterval('ready')).toBe(false)
    expect(ticketPollInterval('picked_up')).toBe(false)
    expect(ticketPollInterval('cancelled')).toBe(false)
  })
})
