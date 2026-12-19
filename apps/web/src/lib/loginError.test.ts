import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import ar from '../../messages/ar.json'
import de from '../../messages/de.json'
import en from '../../messages/en.json'
import es from '../../messages/es.json'
import fr from '../../messages/fr.json'
import it_ from '../../messages/it.json'
import zh from '../../messages/zh.json'
import { loginErrorKey } from './loginError'

function answer(status: number, detail: unknown): AxiosError {
  const response = { status, data: { detail }, statusText: '', headers: {}, config: {} } as AxiosResponse
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', undefined, undefined, response)
}

describe('loginErrorKey', () => {
  it('names the wrong email or password', () => {
    expect(loginErrorKey(answer(401, 'Invalid email or password'))).toBe('loginWrongCredentials')
  })

  it('names a switched-off account by the API words tests/test_auth.py pins', () => {
    expect(loginErrorKey(answer(403, 'Account is inactive'))).toBe('loginAccountInactive')
  })

  it('leaves any other 403 to the API text, so a refused origin is not called a switched-off account', () => {
    expect(loginErrorKey(answer(403, 'Cross-site request refused'))).toBeNull()
  })

  it('names too many attempts, from the lockout or the rate limit', () => {
    expect(loginErrorKey(answer(429, 'Account temporarily locked. Try again after 10:15 UTC.'))).toBe('loginTooManyAttempts')
    expect(loginErrorKey(answer(429, 'Rate limit exceeded: 5 per 1 minute'))).toBe('loginTooManyAttempts')
  })

  it('leaves everything else to the API text', () => {
    expect(loginErrorKey(answer(422, [{ msg: 'value is not a valid email address' }]))).toBeNull()
    expect(loginErrorKey(answer(500, 'Internal Server Error'))).toBeNull()
    expect(loginErrorKey(new AxiosError('Network Error', 'ERR_NETWORK'))).toBeNull()
    expect(loginErrorKey(new Error('boom'))).toBeNull()
  })

  it('has words in every language for every key it can return', () => {
    const keys = ['loginWrongCredentials', 'loginAccountInactive', 'loginTooManyAttempts'] as const
    for (const messages of [es, en, de, fr, it_, zh, ar]) {
      for (const key of keys) expect(messages.auth[key]).toBeTruthy()
    }
  })
})
