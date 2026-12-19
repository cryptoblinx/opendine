import axios, { AxiosError } from 'axios'

import { fallbackError } from './errorMessages'

declare module 'axios' {
  export interface AxiosRequestConfig {
    /** Opt out of the global 401 -> /login redirect below.
     *
     *  For endpoints a page may legitimately call while signed out, where
     *  redirecting would throw a visitor off a public page. */
    skipAuthRedirect?: boolean
  }
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: API_URL,
  timeout: 15000,
  withCredentials: true, // send httpOnly auth cookie on every request
  headers: { 'Content-Type': 'application/json' },
})

function clearClientAuthStorage() {
  if (typeof window === 'undefined') return
  localStorage.removeItem('opendine_auth')
}

// A 401 from the login itself means a wrong email or password, not a session
// that ended: sending that to /login reloaded the page, which wiped the message
// and threw a diner out of a booking.
const ANSWERS_WITH_401 = new Set(['/auth/login'])

export function sessionWasLost(error: AxiosError): boolean {
  if (error.response?.status !== 401) return false
  if (error.config?.skipAuthRedirect === true) return false
  return !ANSWERS_WITH_401.has(error.config?.url ?? '')
}

// Handle 401 by clearing session and redirecting to login
api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    if (sessionWasLost(error) && typeof window !== 'undefined') {
      clearClientAuthStorage()
      // Tell the backend to clear the httpOnly cookie too
      try { await axios.post(`${API_URL}/auth/logout`, {}, { withCredentials: true }) } catch { /* ignore */ }
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

/** FastAPI's `detail` is a plain string for an HTTPException but an ARRAY of
 *  `{ msg, loc }` objects for a 422 validation error. Passing that array
 *  straight into JSX throws "Objects are not valid as a React child", which
 *  unmounts the form and looks to the user like the page is simply refusing to
 *  work — no message, no clue. Every call site must normalise it.
 *
 *  Returns null rather than a generic string when there is nothing usable, so
 *  the caller can fall back to its own localised copy instead of showing
 *  English text inside a Spanish form. */
export function apiErrorDetail(error: unknown): string | null {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((d) => (typeof d === 'string' ? d : (d as { msg?: string })?.msg))
      .filter((m): m is string => Boolean(m))
    return messages.length > 0 ? messages.join(', ') : null
  }
  return null
}

/** True when the API refused the request with a message of its own (a 4xx
 *  with a `detail`): that message is worth showing, and retrying won't help. */
export function isApiRefusal(error: unknown): boolean {
  const status = (error as { response?: { status?: number } })?.response?.status
  return typeof status === 'number' && status < 500 && apiErrorDetail(error) !== null
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    // Never the API address or an env variable: people read this.
    if (!error.response) return fallbackError('network')
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    // Pydantic prefixes the API's own messages ("Invalid phone number") with "Value error, ".
    if (Array.isArray(detail)) return detail.map((d: { msg: string }) => d.msg.replace(/^Value error, /, '')).join(', ')
    return fallbackError('failed')
  }
  if (error instanceof Error) return error.message
  return fallbackError('failed')
}

type PaginatedLike<T> = { items?: unknown } | T[]

export function normalizeItems<T>(payload: PaginatedLike<T> | null | undefined): T[] {
  if (!payload) return []
  if (Array.isArray(payload)) return payload

  const maybeItems = (payload as { items?: unknown }).items
  if (Array.isArray(maybeItems)) return maybeItems as T[]

  if (maybeItems && typeof maybeItems === 'object') {
    return Object.values(maybeItems as Record<string, T>)
  }
  return []
}
