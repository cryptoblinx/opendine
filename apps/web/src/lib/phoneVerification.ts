import type { User } from '@opendine/types'
import { api } from '@/lib/api'

/**
 * Asks the API to text a code. With a phone, the account's number is replaced
 * by that one first (the API normalises it); without, the stored number is used.
 * Errors are axios errors: read the API's `detail` with `getErrorMessage`.
 */
export async function sendPhoneCode(phone?: string): Promise<void> {
  await api.post('/auth/phone/send-code', phone ? { phone } : {})
}

/** Checks the code the diner typed; resolves to the updated user. */
export async function verifyPhoneCode(code: string): Promise<User> {
  const { data } = await api.post<User>('/auth/phone/verify', { code })
  return data
}

/**
 * Where a freshly registered account goes, when the signup earns a detour:
 * a diner the API texted a code at signup (`phone_code_sent`) lands on
 * mis-reservas, open on the code field. Null means "use the role's usual route".
 */
export function postSignupRoute(role: string, phoneCodeSent: boolean | undefined): string | null {
  return role === 'diner' && phoneCodeSent === true ? '/my-bookings?verify-phone=1' : null
}

/**
 * The booking page offers the code only after an inline signup the API texted
 * a code for (`phone_code_sent`), never after a login.
 */
export function shouldOfferPhoneVerification(
  mode: 'login' | 'register',
  phoneCodeSent: boolean | undefined,
): boolean {
  return mode === 'register' && phoneCodeSent === true
}
