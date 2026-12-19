/** Zones a diner can pick on the booking page, and their label keys in `tables`. */

export const ZONE_LABEL_KEY = {
  indoor: 'zoneIndoor',
  outdoor: 'zoneOutdoor',
  terrace: 'zoneTerrace',
  bar: 'zoneBar',
  private: 'zonePrivate',
  other: 'zoneOther',
} as const

export type DinerZone = keyof typeof ZONE_LABEL_KEY

interface ZoneSource {
  diner_zone_choice?: boolean
  diner_zones?: string[]
}

/**
 * The zones to offer, or none. The restaurant decides whether diners choose;
 * a single zone is still offered, since "no preference" stays the other option.
 */
export function dinerZoneOptions(restaurant: ZoneSource | null | undefined): DinerZone[] {
  if (!restaurant?.diner_zone_choice) return []
  return (restaurant.diner_zones ?? []).filter((z): z is DinerZone => z in ZONE_LABEL_KEY)
}
