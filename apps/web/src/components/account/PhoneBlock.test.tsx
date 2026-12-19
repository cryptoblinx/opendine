// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { NextIntlClientProvider } from 'next-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { User } from '@opendine/types'

import messages from '../../../messages/es.json'
import { useAuthStore } from '@/store/auth'
import { PhoneBlock, ME_PHONE_KEY } from './PhoneBlock'

const replace = vi.hoisted(() => vi.fn())
const search = vi.hoisted(() => ({ value: '' }))
vi.mock('next/navigation', () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams(search.value),
}))
const apiGet = vi.hoisted(() => vi.fn())
vi.mock('@/lib/api', () => ({ api: { get: apiGet }, getErrorMessage: (e: unknown) => String(e) }))
const verifyPhoneCode = vi.hoisted(() => vi.fn())
vi.mock('@/lib/phoneVerification', () => ({ sendPhoneCode: vi.fn(), verifyPhoneCode }))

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

let client: QueryClient
function renderIt() {
  return render(
    <QueryClientProvider client={client}>
      <NextIntlClientProvider locale="es" messages={messages}>
        <PhoneBlock />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  search.value = ''
  replace.mockReset()
  apiGet.mockReset()
  verifyPhoneCode.mockReset()
  useAuthStore.setState({ user: makeUser() })
})
afterEach(cleanup)

describe('PhoneBlock', () => {
  it('renders nothing and asks nothing for a non-diner', async () => {
    useAuthStore.setState({ user: makeUser({ role: 'restaurant_admin' }) })
    const { container } = renderIt()
    await Promise.resolve()
    expect(apiGet).not.toHaveBeenCalled()
    expect(container.innerHTML).toBe('')
  })

  it('renders nothing when the API says the account is not a diner', async () => {
    apiGet.mockResolvedValue({ data: makeUser({ role: 'restaurant_admin' }) })
    const { container } = renderIt()
    await vi.waitFor(() => expect(apiGet).toHaveBeenCalled())
    await Promise.resolve()
    expect(container.innerHTML).toBe('')
  })

  it('verifying updates the auth store and the query cache', async () => {
    const user = userEvent.setup()
    search.value = 'verify-phone=1'
    apiGet.mockResolvedValue({ data: makeUser() })
    verifyPhoneCode.mockResolvedValue(makeUser({ phone_verified: true }))
    renderIt()
    await user.type(await screen.findByLabelText(t.codeLabel), '123456')
    await user.click(screen.getByRole('button', { name: t.confirm }))
    expect(await screen.findByText(t.verified)).toBeTruthy()
    expect(useAuthStore.getState().user?.phone_verified).toBe(true)
    expect(client.getQueryData<User>(ME_PHONE_KEY)?.phone_verified).toBe(true)
  })

  it('Saltar drops the signup param and returns to the idle block, not hidden', async () => {
    const user = userEvent.setup()
    search.value = 'verify-phone=1'
    apiGet.mockResolvedValue({ data: makeUser() })
    renderIt()
    await user.click(await screen.findByRole('button', { name: t.skip }))
    expect(replace).toHaveBeenCalledWith('/my-bookings')
    expect(screen.queryByLabelText(t.codeLabel)).toBeNull()
    expect(screen.queryByRole('button', { name: t.skip })).toBeNull()
    expect(screen.getByRole('button', { name: t.verify })).toBeTruthy()
  })

  it('has no Saltar button outside the signup offer', async () => {
    apiGet.mockResolvedValue({ data: makeUser() })
    renderIt()
    await screen.findByRole('button', { name: t.verify })
    expect(screen.queryByRole('button', { name: t.skip })).toBeNull()
  })
})
