/**
 * Booking without an account: the form checks, the request body and the small
 * decisions the booking page and the cancel page make. Pure, so each is tested
 * on its own.
 */

export const GUEST_NAME_MIN = 2
export const GUEST_NAME_MAX = 120

const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export interface GuestForm {
  name: string
  phone: string
  email: string
  privacyAccepted: boolean
}

/** Keys of `book.*` in the message files, one per thing a guest can get wrong. */
export type GuestFieldError =
  | 'guestErrorName'
  | 'guestErrorPhone'
  | 'guestErrorEmail'
  | 'guestErrorPrivacy'

export type GuestFormErrors = Partial<Record<'name' | 'phone' | 'email' | 'privacy', GuestFieldError>>

/** Empty result means the form can go on. */
export function validateGuestForm(form: GuestForm): GuestFormErrors {
  const errors: GuestFormErrors = {}

  const name = form.name.trim()
  if (name.length < GUEST_NAME_MIN || name.length > GUEST_NAME_MAX || /[\r\n]/.test(name)) {
    errors.name = 'guestErrorName'
  }

  if (form.phone.trim() === '') errors.phone = 'guestErrorPhone'

  const email = form.email.trim()
  if (email !== '' && !EMAIL_SHAPE.test(email)) errors.email = 'guestErrorEmail'

  if (!form.privacyAccepted) errors.privacy = 'guestErrorPrivacy'

  return errors
}

export interface GuestBookingInput {
  restaurantId: string
  partySize: number
  date: string
  time: string
  notes: string
  form: GuestForm
  locale: string
  /** Terrace, inside...: only when the diner chose one. */
  zone?: string | null
}

export interface GuestBookingBody {
  restaurant_id: string
  party_size: number
  reservation_date: string
  reservation_start: string
  special_requests: string | null
  guest_name: string
  guest_phone: string
  guest_email: string | null
  privacy_accepted: boolean
  locale: string
  zone?: string
}

/** Body of `POST /reservations/guest`: trimmed text, null for what was left blank. */
export function buildGuestBookingBody(input: GuestBookingInput): GuestBookingBody {
  const notes = input.notes.trim()
  const email = input.form.email.trim()
  return {
    restaurant_id: input.restaurantId,
    party_size: input.partySize,
    reservation_date: input.date,
    reservation_start: input.time,
    special_requests: notes === '' ? null : notes,
    guest_name: input.form.name.trim(),
    guest_phone: input.form.phone.trim(),
    guest_email: email === '' ? null : email,
    privacy_accepted: input.form.privacyAccepted,
    locale: input.locale,
    ...(input.zone ? { zone: input.zone } : {}),
  }
}

/**
 * The cancel token from a URL fragment (`#t=<token>`). Null when there is none,
 * so the page can say the link is not valid without calling the API.
 */
export function readGuestToken(hash: string): string | null {
  const fragment = hash.startsWith('#') ? hash.slice(1) : hash
  const token = new URLSearchParams(fragment).get('t')?.trim()
  return token ? token : null
}

/** What the done step tells a guest: an email with a cancel link, or "call us". */
export function guestDoneMessageKey(hasEmail: boolean): 'guestDoneEmail' | 'guestDoneNoEmail' {
  return hasEmail ? 'guestDoneEmail' : 'guestDoneNoEmail'
}
