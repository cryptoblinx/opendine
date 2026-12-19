import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'
import { getErrorMessage, sessionWasLost } from './api'

function refused(status: number, url: string, extra: Partial<InternalAxiosRequestConfig> = {}): AxiosError {
  const config = { url, headers: {}, ...extra } as InternalAxiosRequestConfig
  const response = { status, data: {}, statusText: '', headers: {}, config } as AxiosResponse
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, undefined, response)
}

describe('sessionWasLost', () => {
  it('is a 401 from anything that needs the session', () => {
    expect(sessionWasLost(refused(401, '/restaurants/me'))).toBe(true)
  })

  it('is not a wrong email or password: that 401 is the login form\'s own answer', () => {
    // Treating it as a lost session reloaded /login, which wiped the message
    // and threw a diner out of a booking.
    expect(sessionWasLost(refused(401, '/auth/login'))).toBe(false)
  })

  it('is not a request that opted out', () => {
    expect(sessionWasLost(refused(401, '/auth/me', { skipAuthRedirect: true }))).toBe(false)
  })

  it('is not any other status', () => {
    expect(sessionWasLost(refused(403, '/restaurants/me'))).toBe(false)
    expect(sessionWasLost(new AxiosError('Network Error', 'ERR_NETWORK'))).toBe(false)
  })
})

describe('getErrorMessage', () => {
  function withDetail(detail: unknown): AxiosError {
    const config = { url: '/reservations/guest', headers: {} } as InternalAxiosRequestConfig
    const response = { status: 422, data: { detail }, statusText: '', headers: {}, config } as AxiosResponse
    return new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, undefined, response)
  }

  it('shows the API message as it is', () => {
    expect(getErrorMessage(withDetail('Enlace no válido o caducado'))).toBe('Enlace no válido o caducado')
  })

  it("drops Pydantic's prefix from the API's own field messages", () => {
    const detail = [{ loc: ['body', 'guest_phone'], msg: 'Value error, Teléfono no válido', type: 'value_error' }]
    expect(getErrorMessage(withDetail(detail))).toBe('Teléfono no válido')
  })
})
