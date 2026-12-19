import { AxiosError, type AxiosResponse } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, getErrorMessage } from '@/lib/api'
import {
  postSignupRoute,
  sendPhoneCode,
  shouldOfferPhoneVerification,
  verifyPhoneCode,
} from './phoneVerification'

afterEach(() => vi.restoreAllMocks())

function apiError(status: number, detail: string): AxiosError {
  const error = new AxiosError('failed')
  error.response = { status, data: { detail } } as AxiosResponse
  return error
}

describe('sendPhoneCode', () => {
  it('posts an empty body when no phone is given', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: null })
    await sendPhoneCode()
    expect(post).toHaveBeenCalledWith('/auth/phone/send-code', {})
  })

  it('posts the new phone when one is given', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: null })
    await sendPhoneCode('612345678')
    expect(post).toHaveBeenCalledWith('/auth/phone/send-code', { phone: '612345678' })
  })

  it("surfaces the API's detail when SMS is unavailable", async () => {
    const detail = 'La verificación por SMS no está disponible ahora.'
    vi.spyOn(api, 'post').mockRejectedValue(apiError(503, detail))
    const caught = await sendPhoneCode().catch((e: unknown) => e)
    expect(getErrorMessage(caught)).toBe(detail)
  })
})

describe('verifyPhoneCode', () => {
  it('posts the code and returns the user', async () => {
    const user = { id: 'u1', phone_verified: true }
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: user })
    await expect(verifyPhoneCode('123456')).resolves.toEqual(user)
    expect(post).toHaveBeenCalledWith('/auth/phone/verify', { code: '123456' })
  })

  it("surfaces the API's detail for a wrong code", async () => {
    const detail = 'Código incorrecto o caducado'
    vi.spyOn(api, 'post').mockRejectedValue(apiError(400, detail))
    const caught = await verifyPhoneCode('000000').catch((e: unknown) => e)
    expect(getErrorMessage(caught)).toBe(detail)
  })
})

describe('postSignupRoute', () => {
  it('sends a diner who was texted a code to the code step on mis-reservas', () => {
    expect(postSignupRoute('diner', true)).toBe('/my-bookings?verify-phone=1')
  })

  it.each([
    ['diner', false],
    ['diner', undefined],
    ['restaurant_admin', true],
    ['partner', true],
  ])('keeps the usual route for %s when phone_code_sent is %j', (role, sent) => {
    expect(postSignupRoute(role, sent)).toBeNull()
  })
})

describe('shouldOfferPhoneVerification', () => {
  it('offers after a register that texted a code', () => {
    expect(shouldOfferPhoneVerification('register', true)).toBe(true)
  })

  it('does not offer when no code went out, or after a login', () => {
    // No code: Verify not configured, the send failed, or a country we do not text.
    expect(shouldOfferPhoneVerification('register', false)).toBe(false)
    expect(shouldOfferPhoneVerification('register', undefined)).toBe(false)
    expect(shouldOfferPhoneVerification('login', true)).toBe(false)
  })
})
