import type { Reservation } from '@opendine/types'

/** The most bookings GET /reservations/restaurant/{id} returns in one page. */
export const RESERVATIONS_PAGE_SIZE = 200

type ReservationsPage = { items: Reservation[]; pages: number }
/** Narrow the list to a date range, both ends included (YYYY-MM-DD). */
type ReservationFilters = { date_from?: string; date_to?: string }
type GetPage = (
  url: string,
  config: { params: ReservationFilters & { size: number; page: number } },
) => Promise<{ data: ReservationsPage }>

/**
 * Every booking a restaurant has — or every one matching `filters` — fetched
 * page by page. The API refuses a page larger than RESERVATIONS_PAGE_SIZE
 * with a 422, so a single request for "all of them" loads nothing, which is
 * what broke the analytics page.
 */
export async function fetchAllReservations(
  get: GetPage,
  restaurantId: string,
  filters: ReservationFilters = {},
): Promise<Reservation[]> {
  const pages: Reservation[][] = []
  for (let page = 1, last = 1; page <= last; page++) {
    const res = await get(`/reservations/restaurant/${restaurantId}`, {
      params: { ...filters, size: RESERVATIONS_PAGE_SIZE, page },
    })
    pages.push(res.data.items)
    last = res.data.pages
  }
  return pages.flat()
}
