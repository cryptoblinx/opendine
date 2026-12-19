import { describe, expect, it } from 'vitest'
import type { Reservation } from '@opendine/types'
import { fetchAllReservations, RESERVATIONS_PAGE_SIZE } from './fetchAllReservations'

type Params = { size: number; page: number; date_from?: string; date_to?: string }

// A stand-in for GET /reservations/restaurant/{id}: it refuses a page size
// above 200 with a 422, as the API does, and serves `total` bookings.
function fakeApi(total: number) {
  const calls: Params[] = []
  const get = async (url: string, config: { params: Params }) => {
    const { size, page } = config.params
    calls.push({ ...config.params })
    if (size > 200) throw new Error(`422: size ${size} is above the API's limit`)
    const items = Array.from({ length: total }, (_, i) => ({ id: `r${i + 1}` }) as Reservation)
    return { data: { items: items.slice((page - 1) * size, page * size), pages: Math.ceil(total / size) } }
  }
  return { get, calls }
}

describe('fetchAllReservations', () => {
  it('returns every booking, across pages, in order', async () => {
    const { get } = fakeApi(450)

    const all = await fetchAllReservations(get, 'rest-1')

    expect(all).toHaveLength(450)
    expect(all[0].id).toBe('r1')
    expect(all[449].id).toBe('r450')
  })

  it('never asks for more than the API allows per page', async () => {
    const { get, calls } = fakeApi(450)

    await fetchAllReservations(get, 'rest-1')

    expect(RESERVATIONS_PAGE_SIZE).toBe(200)
    expect(calls).toEqual([
      { size: 200, page: 1 },
      { size: 200, page: 2 },
      { size: 200, page: 3 },
    ])
  })

  it('sends extra filters, such as one month, with every page', async () => {
    const { get, calls } = fakeApi(450)
    const september = { date_from: '2026-09-01', date_to: '2026-09-30' }

    await fetchAllReservations(get, 'rest-1', september)

    expect(calls).toEqual([1, 2, 3].map((page) => ({ size: 200, page, ...september })))
  })

  it('makes one call and returns nothing for a restaurant with no bookings', async () => {
    const { get, calls } = fakeApi(0)

    const all = await fetchAllReservations(get, 'rest-1')

    expect(all).toEqual([])
    expect(calls).toHaveLength(1)
  })
})
