import type { Restaurant, UserRole } from '@opendine/types'

/**
 * Where a newly-authenticated owner belongs.
 *
 * The app runs two products on one account model, so "signed in" does not say
 * which dashboard to open — and the question was previously not asked at all.
 * Login pushed every restaurant_admin to `/dashboard`, so an owner whose only
 * restaurant was a takeaway bar landed on the reservations dashboard, a
 * product they do not have, and could reach their own only by typing the
 * `/takeaway` URL from memory. Onboarding bounced them the same way.
 *
 * The rule lives here rather than at each call site because it was already
 * being made in two places, and a routing rule duplicated is a routing rule
 * that drifts.
 *
 * An owner of BOTH products goes to reservations: it is the larger surface,
 * and it keeps those accounts landing exactly where they already did.
 */
export function dashboardRouteFor(restaurants: Restaurant[] | undefined): string {
  // Not "no restaurants" but "no answer" — both mean there is nothing to route
  // by, and onboarding is the only screen that works without one.
  if (!Array.isArray(restaurants) || restaurants.length === 0) return '/onboarding'

  if (restaurants.some(r => r.restaurant_type === 'reservations')) return '/dashboard'
  if (restaurants.some(r => r.restaurant_type === 'takeaway')) return '/takeaway/dashboard'

  // A type this build does not know about. Reservations is the safe landing:
  // it is the product that does not gate on owning a bar, so an unrecognised
  // value degrades to a working page rather than a redirect loop.
  return '/dashboard'
}

/**
 * Where a newly-authenticated user of a given role belongs, when the role alone
 * decides it. `null` for an owner: their dashboard depends on which product
 * they own, so they go through `dashboardRouteFor` once /restaurants/me
 * resolves. `null` for staff too: they go through `staffHomeRoute` once
 * /staff/me/memberships resolves.
 *
 * Signup and login both fell through to `/dashboard` for any role they did not
 * name, which showed a diner (comensal) the restaurant admin panel.
 */
export function homeRouteForRole(role: UserRole): string | null {
  switch (role) {
    case 'diner':
      return '/my-bookings'
    case 'platform_admin':
      return '/admin'
    case 'restaurant_staff':
    case 'restaurant_admin':
      return null
  }
}

/** One restaurant a staff member works at, as /staff/me/memberships returns it. */
export interface StaffMembership {
  staff_id: string
  restaurant_id: string
  restaurant_name: string
  role: 'manager' | 'host' | 'server' | 'runner' | 'staff'
}

/** A worker's own page: clocking in and out, breaks, shifts, corrections. */
export const STAFF_CLOCK_ROUTE = '/my-shift'

/**
 * Where a staff member belongs. Staff only clock in and out; managers keep the panel; every other role gets their own clock, and so does
 * someone removed from every team, because that page tells them so.
 *
 * `undefined` (still loading, or the request failed) keeps them where they
 * are. The API refuses the panel to non-managers whatever the web shows.
 */
export function staffHomeRoute(memberships: StaffMembership[] | undefined): string | null {
  if (!Array.isArray(memberships)) return null
  return memberships.some(m => m.role === 'manager') ? '/dashboard' : STAFF_CLOCK_ROUTE
}

/**
 * Whether the account owns its restaurant, and so sees the owner's business:
 * the tax id and onboarding. Managers run the panel but never see the tax id
 * and are never sent to onboarding. The API enforces the same.
 */
export function isRestaurantOwner(role: UserRole | undefined): boolean {
  return role === 'restaurant_admin'
}

/** Whether a role may see the restaurant dashboard at all. */
export function belongsOnOwnerDashboard(role: UserRole): boolean {
  return role === 'restaurant_admin' || role === 'restaurant_staff'
}

/**
 * Where an owner on the RESERVATIONS panel must be sent instead, or `null` to
 * stay.
 *
 * Reservations and takeaway are separate products with separate panels, chosen
 * at signup. The takeaway panel already evicted owners without a bar; this one
 * did not, so a takeaway-only owner who opened `/dashboard` got the
 * reservations UI wrapped around their bar. It defers to `dashboardRouteFor`,
 * which is why it cannot ping-pong with the takeaway guard: an owner with no
 * restaurant at all goes to onboarding, never back to `/takeaway/dashboard`.
 *
 * `undefined` (still loading, or the request failed) keeps the owner where
 * they are — a dropped connection must not throw anyone out of their panel.
 */
export function reservationsPanelRedirect(
  restaurants: Restaurant[] | undefined,
): string | null {
  if (!Array.isArray(restaurants)) return null
  const home = dashboardRouteFor(restaurants)
  return home === '/dashboard' ? null : home
}
