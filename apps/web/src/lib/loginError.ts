import { AxiosError } from 'axios'

/** Keys under `auth` in messages/*.json. */
export type LoginErrorKey = 'loginWrongCredentials' | 'loginAccountInactive' | 'loginTooManyAttempts'

// The API's words for a switched-off account (apps/api/app/routers/auth.py),
// pinned by apps/api/tests/test_auth.py. Matched by the words, not the status,
// because the cross-site guard answers 403 too.
const ACCOUNT_INACTIVE = 'Account is inactive'

/**
 * Which of our own messages a refused login shows, or null to show the API's
 * text. The API answers in English; the login forms speak the visitor's
 * language, so the answers people actually meet get words of their own.
 */
export function loginErrorKey(error: unknown): LoginErrorKey | null {
  if (!(error instanceof AxiosError) || !error.response) return null
  const { status, data } = error.response
  if (status === 401) return 'loginWrongCredentials'
  if (status === 403 && data?.detail === ACCOUNT_INACTIVE) return 'loginAccountInactive'
  // The lockout after repeated wrong passwords, or the per-minute rate limit.
  if (status === 429) return 'loginTooManyAttempts'
  return null
}
