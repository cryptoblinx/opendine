import { describe, expect, it } from 'vitest'
import type { Restaurant, RestaurantType } from '@opendine/types'
import {
  belongsOnOwnerDashboard,
  dashboardRouteFor,
  homeRouteForRole,
  isRestaurantOwner,
  reservationsPanelRedirect,
  staffHomeRoute,
  type StaffMembership,
} from './postAuthRoute'

/**
 * The app runs two products on one account model, so "signed in" does not say
 * which dashboard to open. Login answered that by not asking — it pushed every
 * restaurant_admin to /dashboard, stranding takeaway-bar owners on a product
 * they do not have. These pin the rule that replaced it.
 *
 * Built from the real `Restaurant` type rather than a cast partial: the whole
 * reason this class of bug kept recurring is that `restaurant_type` was absent
 * from the type, so a fixture that casts its way past the compiler would be
 * reintroducing exactly the blindness under test.
 */
function restaurant(restaurant_type: RestaurantType, name: string): Restaurant {
  return {
    id: `id-${name}`,
    slug: name,
    name,
    cuisine_type: 'other',
    price_range: 1,
    address: '',
    city: 'Valencia',
    postal_code: '46001',
    country: 'ES',
    duration_1_2: 90,
    duration_3_4: 120,
    duration_5_plus: 150,
    slot_interval_minutes: 15,
    approval_status: 'approved',
    restaurant_type,
    is_active: true,
    owner_id: 'owner-1',
    created_at: '2026-09-01T00:00:00Z',
    updated_at: '2026-09-01T00:00:00Z',
  }
}

const BAR = restaurant('takeaway', 'bar-pepe')
const DINING_ROOM = restaurant('reservations', 'la-cuina')

describe('dashboardRouteFor', () => {
  describe('routes to the product the owner actually has', () => {
    it('sends a takeaway-only owner to the takeaway dashboard', () => {
      // The reported bug: this returned /dashboard for everyone.
      expect(dashboardRouteFor([BAR])).toBe('/takeaway/dashboard')
    })

    it('sends a reservations-only owner to the reservations dashboard', () => {
      expect(dashboardRouteFor([DINING_ROOM])).toBe('/dashboard')
    })
  })

  describe('an owner of both products', () => {
    it('goes to reservations, the larger surface', () => {
      expect(dashboardRouteFor([BAR, DINING_ROOM])).toBe('/dashboard')
    })

    it('does not depend on the order the API returned them in', () => {
      // /restaurants/me orders by NAME across both products, so the list order
      // is a property of what the owner happened to call their businesses.
      // Routing must not be decided by that. "bar-pepe" sorts before
      // "la-cuina", so these two cases genuinely differ in input order.
      expect(dashboardRouteFor([BAR, DINING_ROOM])).toBe(
        dashboardRouteFor([DINING_ROOM, BAR]),
      )
    })
  })

  describe('when there is nothing to route by', () => {
    it('sends an owner with no restaurants to onboarding', () => {
      expect(dashboardRouteFor([])).toBe('/onboarding')
    })

    it('treats an unresolved request as nothing to route by', () => {
      // The caller may hand over `undefined` while the request is in flight or
      // after it failed. Onboarding is the only screen that works without a
      // restaurant, so it is the honest destination either way.
      expect(dashboardRouteFor(undefined)).toBe('/onboarding')
    })
  })

  it('falls back to reservations for a type this build does not know', () => {
    // A product added server-side before the client is updated. Reservations
    // is the safe landing because it is the dashboard that does not gate on
    // owning a bar, so an unrecognised value degrades to a working page
    // instead of a redirect loop against the takeaway gate.
    const unknown = { ...BAR, restaurant_type: 'catering' as RestaurantType }
    expect(dashboardRouteFor([unknown])).toBe('/dashboard')
  })
})

describe('homeRouteForRole', () => {
  it('sends a diner to their reservations, not the owner dashboard', () => {
    // The reported bug: signing up or logging in as a comensal fell through
    // to /dashboard and showed a diner the restaurant admin panel.
    expect(homeRouteForRole('diner')).toBe('/my-bookings')
  })

  it('sends a platform admin to the admin panel', () => {
    expect(homeRouteForRole('platform_admin')).toBe('/admin')
  })

  it('has no fixed answer for staff — that depends on whether they manage', () => {
    // Staff are routed by staffHomeRoute once /staff/me/memberships resolves.
    expect(homeRouteForRole('restaurant_staff')).toBeNull()
  })

  it('has no fixed answer for an owner — that depends on what they own', () => {
    // Owners are routed by dashboardRouteFor once /restaurants/me resolves.
    expect(homeRouteForRole('restaurant_admin')).toBeNull()
  })
})

/** Staff only clock in and out; managers keep the panel. */
describe('staffHomeRoute', () => {
  function membership(role: StaffMembership['role'], restaurant_id = 'r1'): StaffMembership {
    return { staff_id: `s-${role}-${restaurant_id}`, restaurant_id, restaurant_name: 'Casa', role }
  }

  it('sends a manager to the panel', () => {
    expect(staffHomeRoute([membership('manager')])).toBe('/dashboard')
  })

  it('sends every other role to their own clock', () => {
    for (const role of ['host', 'server', 'runner', 'staff'] as const) {
      expect(staffHomeRoute([membership(role)])).toBe('/my-shift')
    }
  })

  it('sends someone who manages one restaurant to the panel, even if they serve at another', () => {
    expect(staffHomeRoute([membership('server'), membership('manager', 'r2')])).toBe('/dashboard')
  })

  it('sends someone removed from every team to the clock page, which tells them so', () => {
    expect(staffHomeRoute([])).toBe('/my-shift')
  })

  it('keeps them where they are while the answer is loading', () => {
    expect(staffHomeRoute(undefined)).toBeNull()
  })
})

/** Managers run the panel but never see the tax id and are never sent to onboarding. */
describe('isRestaurantOwner', () => {
  it('is true for an owner account', () => {
    expect(isRestaurantOwner('restaurant_admin')).toBe(true)
  })

  it('is false for staff, managers included', () => {
    expect(isRestaurantOwner('restaurant_staff')).toBe(false)
  })

  it('is false for diners, platform admins and a signed-out visitor', () => {
    expect(isRestaurantOwner('diner')).toBe(false)
    expect(isRestaurantOwner('platform_admin')).toBe(false)
    expect(isRestaurantOwner(undefined)).toBe(false)
  })
})

describe('belongsOnOwnerDashboard', () => {
  it('lets owners and staff in', () => {
    expect(belongsOnOwnerDashboard('restaurant_admin')).toBe(true)
    expect(belongsOnOwnerDashboard('restaurant_staff')).toBe(true)
  })

  it('keeps diners and platform admins out', () => {
    // A diner who types /dashboard, or whose stale tab reloads it, must be
    // sent home instead of shown a restaurant's admin panel.
    expect(belongsOnOwnerDashboard('diner')).toBe(false)
    expect(belongsOnOwnerDashboard('platform_admin')).toBe(false)
  })
})

describe('reservationsPanelRedirect', () => {
  it('sends a takeaway-only owner to their own panel', () => {
    expect(reservationsPanelRedirect([restaurant('takeaway', 'Bar')])).toBe('/takeaway/dashboard')
  })

  it('keeps an owner who has reservations, including owners of both products', () => {
    expect(reservationsPanelRedirect([restaurant('reservations', 'Casa')])).toBeNull()
    expect(
      reservationsPanelRedirect([restaurant('takeaway', 'Bar'), restaurant('reservations', 'Casa')]),
    ).toBeNull()
  })

  it('sends an owner with no restaurant to onboarding, never back to the takeaway panel', () => {
    // The takeaway panel sends owners without a bar to /dashboard. If this
    // answered /takeaway/dashboard for an empty list the two would loop.
    expect(reservationsPanelRedirect([])).toBe('/onboarding')
  })

  it('does nothing while the answer is unknown', () => {
    expect(reservationsPanelRedirect(undefined)).toBeNull()
  })
})
