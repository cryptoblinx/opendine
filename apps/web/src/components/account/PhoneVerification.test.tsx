// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { NextIntlClientProvider } from 'next-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { User } from '@opendine/types'

import { useAuthStore } from '@/store/auth'
import messages from '../../../messages/es.json'
import { PhoneVerification } from './PhoneVerification'

const sendPhoneCode = vi.hoisted(() => vi.fn())
const verifyPhoneCode = vi.hoisted(() => vi.fn())
vi.mock('@/lib/phoneVerification', () => ({ sendPhoneCode, verifyPhoneCode }))

const t = messages.phoneVerification

function makeUser(over: Partial<User> = {}): User {
  return {
    id: 'u1',
    email: 'ana@example.com',
    full_name: 'Ana',
    phone: '+34612345678',
    phone_verified: false,
    role: 'diner',
    preferred_language: 'es',
    created_at: '',
    updated_at: '',
    ...over,
  }
}

function renderIt(props: Parameters<typeof PhoneVerification>[0]) {
  return render(
    <NextIntlClientProvider locale="es" messages={messages}>
      <PhoneVerification {...props} />
    </NextIntlClientProvider>,
  )
}

beforeEach(() => {
  sendPhoneCode.mockReset().mockResolvedValue(undefined)
  verifyPhoneCode.mockReset()
})
afterEach(cleanup)

describe('PhoneVerification', () => {
  it('shows a verified number with a mark and no buttons', () => {
    renderIt({ user: makeUser({ phone_verified: true }) })
    expect(screen.getByText('+34612345678')).toBeTruthy()
    expect(screen.getByText(t.verified)).toBeTruthy()
    expect(screen.queryAllByRole('button')).toHaveLength(0)
  })

  it('sends a code and shows the code field when Verificar is clicked', async () => {
    const user = userEvent.setup()
    renderIt({ user: makeUser() })
    expect(screen.queryByLabelText(t.codeLabel)).toBeNull()
    await user.click(screen.getByRole('button', { name: t.verify }))
    expect(sendPhoneCode).toHaveBeenCalledTimes(1)
    expect(sendPhoneCode).toHaveBeenCalledWith(undefined)
    expect(await screen.findByLabelText(t.codeLabel)).toBeTruthy()
  })

  it('verifies a 6-digit code and then shows verified', async () => {
    const user = userEvent.setup()
    verifyPhoneCode.mockResolvedValue(makeUser({ phone_verified: true }))
    renderIt({ user: makeUser(), startInCodeStep: true })
    await user.type(screen.getByLabelText(t.codeLabel), '123456')
    await user.click(screen.getByRole('button', { name: t.confirm }))
    expect(verifyPhoneCode).toHaveBeenCalledWith('123456')
    expect(await screen.findByText(t.verified)).toBeTruthy()
  })

  it('shows the API error when the code is wrong', async () => {
    const user = userEvent.setup()
    verifyPhoneCode.mockRejectedValue(new Error('Código incorrecto o caducado'))
    renderIt({ user: makeUser(), startInCodeStep: true })
    await user.type(screen.getByLabelText(t.codeLabel), '000000')
    await user.click(screen.getByRole('button', { name: t.confirm }))
    expect(await screen.findByText('Código incorrecto o caducado')).toBeTruthy()
  })

  it('startInCodeStep shows the code field without sending, and Saltar calls onDone', async () => {
    const user = userEvent.setup()
    const onDone = vi.fn()
    renderIt({ user: makeUser(), startInCodeStep: true, onDone })
    expect(screen.getByLabelText(t.codeLabel)).toBeTruthy()
    expect(screen.getByText(t.codeSent)).toBeTruthy()
    expect(sendPhoneCode).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: t.skip }))
    expect(onDone).toHaveBeenCalledTimes(1)
    expect(verifyPhoneCode).not.toHaveBeenCalled()
  })

  it('Reenviar sends another code', async () => {
    const user = userEvent.setup()
    renderIt({ user: makeUser(), startInCodeStep: true })
    await user.click(screen.getByRole('button', { name: t.resend }))
    await waitFor(() => expect(sendPhoneCode).toHaveBeenCalledTimes(1))
  })

  it('Cambiar shows a phone field with the +34 hint and sends the new number', async () => {
    const user = userEvent.setup()
    renderIt({ user: makeUser() })
    await user.click(screen.getByRole('button', { name: t.change }))
    expect(screen.getByText(t.phoneHint)).toBeTruthy()
    await user.type(screen.getByLabelText(t.phoneLabel), '699111222')
    await user.click(screen.getByRole('button', { name: t.sendCode }))
    expect(sendPhoneCode).toHaveBeenCalledWith('699111222')
    expect(await screen.findByLabelText(t.codeLabel)).toBeTruthy()
  })

  it('hides Saltar when no onDone is given', () => {
    renderIt({ user: makeUser(), startInCodeStep: true })
    expect(screen.queryByRole('button', { name: t.skip })).toBeNull()
  })

  it('verifying writes the auth store and reports the verified user', async () => {
    const user = userEvent.setup()
    const onUserChange = vi.fn()
    const verified = makeUser({ phone_verified: true })
    verifyPhoneCode.mockResolvedValue(verified)
    useAuthStore.setState({ user: makeUser() })
    renderIt({ user: makeUser(), startInCodeStep: true, onUserChange })
    await user.type(screen.getByLabelText(t.codeLabel), '123456')
    await user.click(screen.getByRole('button', { name: t.confirm }))
    await screen.findByText(t.verified)
    expect(useAuthStore.getState().user?.phone_verified).toBe(true)
    expect(onUserChange).toHaveBeenCalledWith(verified)
  })

  it('reports the new unverified phone after a change', async () => {
    const user = userEvent.setup()
    const onUserChange = vi.fn()
    renderIt({ user: makeUser(), onUserChange })
    await user.click(screen.getByRole('button', { name: t.change }))
    await user.type(screen.getByLabelText(t.phoneLabel), '699111222')
    await user.click(screen.getByRole('button', { name: t.sendCode }))
    await screen.findByLabelText(t.codeLabel)
    expect(onUserChange).toHaveBeenCalledWith(expect.objectContaining({ phone: '699111222', phone_verified: false }))
  })

  it('follows a changed user prop', () => {
    const view = renderIt({ user: makeUser() })
    expect(screen.getByRole('button', { name: t.verify })).toBeTruthy()
    view.rerender(
      <NextIntlClientProvider locale="es" messages={messages}>
        <PhoneVerification user={makeUser({ phone_verified: true })} />
      </NextIntlClientProvider>,
    )
    expect(screen.getByText(t.verified)).toBeTruthy()
    expect(screen.queryAllByRole('button')).toHaveLength(0)
  })
})
