// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { NextIntlClientProvider } from 'next-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useAuthStore } from '@/store/auth'
import messages from '../../../../messages/es.json'
import BookingWidgetPage from './page'

const post = vi.hoisted(() => vi.fn())
const get = vi.hoisted(() => vi.fn())

vi.mock('next/navigation', () => ({ useParams: () => ({ slug: 'el-carmen' }) }))
vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/api')>()
  return { ...actual, api: { get, post } }
})

const t = messages.book

function answerGets(url: string) {
  if (url.startsWith('/restaurants/slug/')) {
    return Promise.resolve({
      data: { id: 'r1', name: 'El Carmen', city: 'Madrid', price_range: 2, cover_image_url: null, cancellation_policy: null },
    })
  }
  if (url === '/availability') {
    return Promise.resolve({ data: { slots: [{ time: '21:00', available: true }] } })
  }
  return Promise.resolve({ data: [] })
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <NextIntlClientProvider locale="es" messages={messages} timeZone="Europe/Madrid">
        <BookingWidgetPage />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  )
}

// FloatingInput draws its label as a sibling, not a <label for>, so find the input next to the text.
function field(label: string): HTMLInputElement {
  const input = screen.getByText(label).parentElement?.querySelector('input')
  if (!input) throw new Error(`no input for ${label}`)
  return input
}

async function reachGuestForm(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('button', { name: '21:00' }))
}

async function reachConfirm(user: ReturnType<typeof userEvent.setup>) {
  await reachGuestForm(user)
  await user.type(field(t.guestLabelName), 'Ana')
  await user.type(field(t.guestLabelPhone), '612345678')
  await user.click(screen.getByRole('checkbox'))
  await user.click(screen.getByRole('button', { name: t.guestContinue }))
}

function unreachable(): AxiosError {
  const config = { url: '/reservations/guest', headers: {} } as InternalAxiosRequestConfig
  return new AxiosError('Network Error', 'ERR_NETWORK', config)
}

function refusedWith(status: number, detail: string | undefined): AxiosError {
  const config = { url: '/reservations/guest', headers: {} } as InternalAxiosRequestConfig
  const response = { status, data: detail ? { detail } : 'Internal Server Error', statusText: '', headers: {}, config } as AxiosResponse
  return new AxiosError(`Request failed with status code ${status}`, 'ERR_BAD_REQUEST', config, undefined, response)
}

describe('/book/[slug] without an account', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null })
    get.mockReset()
    post.mockReset()
    get.mockImplementation(answerGets)
  })
  afterEach(cleanup)

  it('offers the guest form first, with no password field', async () => {
    const user = userEvent.setup()
    renderPage()
    await reachGuestForm(user)

    expect(screen.getByText(t.guestTitle)).toBeTruthy()
    expect(field(t.guestLabelName)).toBeTruthy()
    expect(field(t.guestLabelEmail)).toBeTruthy()
    expect(screen.queryByLabelText(t.labelPassword)).toBeNull()
    // No NEXT_PUBLIC_PRIVACY_URL in tests: the consent text shows without a link.
    expect(screen.queryByRole('link', { name: 'Política de Privacidad' })).toBeNull()
  })

  it('stops on the form and says what is missing', async () => {
    const user = userEvent.setup()
    renderPage()
    await reachGuestForm(user)
    await user.click(screen.getByRole('button', { name: t.guestContinue }))

    expect(screen.getByText(t.guestErrorName)).toBeTruthy()
    expect(screen.getByText(t.guestErrorPhone)).toBeTruthy()
    expect(screen.getByText(t.guestErrorPrivacy)).toBeTruthy()
    expect(post).not.toHaveBeenCalled()
  })

  it('books through the guest endpoint, with no login', async () => {
    post.mockResolvedValueOnce({ data: { id: 'g1', has_email: false } })
    const user = userEvent.setup()
    renderPage()
    await reachGuestForm(user)

    await user.type(field(t.guestLabelName), '  Ana García ')
    await user.type(field(t.guestLabelPhone), '612 345 678')
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: t.guestContinue }))
    await user.click(screen.getByRole('button', { name: t.confirmBooking }))

    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post).toHaveBeenCalledWith('/reservations/guest', {
      restaurant_id: 'r1',
      party_size: 2,
      reservation_date: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
      reservation_start: '21:00',
      special_requests: null,
      guest_name: 'Ana García',
      guest_phone: '612 345 678',
      guest_email: null,
      privacy_accepted: true,
      locale: 'es',
    })
    expect(await screen.findByText(t.guestDoneNoEmail)).toBeTruthy()
    expect(screen.queryByText(/Ver mis reservas/)).toBeNull()
  })

  it('tells a guest who gave an email that the cancel link is on its way', async () => {
    post.mockResolvedValueOnce({ data: { id: 'g1', has_email: true } })
    const user = userEvent.setup()
    renderPage()
    await reachGuestForm(user)

    await user.type(field(t.guestLabelName), 'Ana')
    await user.type(field(t.guestLabelPhone), '612345678')
    await user.type(field(t.guestLabelEmail), 'ana@example.com')
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: t.guestContinue }))
    await user.click(screen.getByRole('button', { name: t.confirmBooking }))

    expect(await screen.findByText(t.guestDoneEmail)).toBeTruthy()
    expect(post.mock.calls[0][1].guest_email).toBe('ana@example.com')
  })

  it('shows the API message when the booking is refused', async () => {
    post.mockRejectedValueOnce(refusedWith(422, 'Esa hora ya no está libre'))
    const user = userEvent.setup()
    renderPage()
    await reachConfirm(user)

    await user.click(screen.getByRole('button', { name: t.confirmBooking }))

    expect(await screen.findByText('Esa hora ya no está libre')).toBeTruthy()
    expect(screen.queryByText(t.guestDoneNoEmail)).toBeNull()
    expect(screen.queryByRole('button', { name: t.retry })).toBeNull()
  })

  it('says it plainly, with a retry, when the API cannot be reached', async () => {
    post.mockRejectedValueOnce(unreachable()).mockResolvedValueOnce({ data: { has_email: false } })
    const user = userEvent.setup()
    renderPage()
    await reachConfirm(user)

    await user.click(screen.getByRole('button', { name: t.confirmBooking }))

    expect(await screen.findByText(t.bookingFailed)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/https?:|localhost|NEXT_PUBLIC/)
    await user.click(screen.getByRole('button', { name: t.retry }))
    expect(await screen.findByText(t.guestDoneNoEmail)).toBeTruthy()
    expect(post).toHaveBeenCalledTimes(2)
  })

  it('says it plainly when the server fails', async () => {
    post.mockRejectedValueOnce(refusedWith(500, undefined))
    const user = userEvent.setup()
    renderPage()
    await reachConfirm(user)

    await user.click(screen.getByRole('button', { name: t.confirmBooking }))

    expect(await screen.findByText(t.bookingFailed)).toBeTruthy()
    expect(screen.getByRole('button', { name: t.retry })).toBeTruthy()
  })

  it('keeps the account forms one tap away, and back', async () => {
    const user = userEvent.setup()
    renderPage()
    await reachGuestForm(user)

    await user.click(screen.getByRole('button', { name: t.haveAccount }))
    expect(field(t.labelPassword)).toBeTruthy()

    await user.click(screen.getByRole('button', { name: t.bookWithoutAccount }))
    expect(field(t.guestLabelName)).toBeTruthy()
  })
})

describe('/book/[slug] when the restaurant does not load', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null })
    get.mockReset()
    post.mockReset()
  })
  afterEach(cleanup)

  it('says the restaurant does not exist only when the API says so', async () => {
    get.mockImplementation((url: string) =>
      url.startsWith('/restaurants/slug/') ? Promise.reject(refusedWith(404, 'Restaurant not found')) : answerGets(url),
    )
    renderPage()

    expect(await screen.findByText(t.notFound)).toBeTruthy()
    expect(screen.queryByRole('button', { name: t.retry })).toBeNull()
  })

  it('offers a retry when the API cannot be reached, and loads on it', async () => {
    let first = true
    get.mockImplementation((url: string) => {
      if (url.startsWith('/restaurants/slug/') && first) {
        first = false
        return Promise.reject(unreachable())
      }
      return answerGets(url)
    })
    const user = userEvent.setup()
    renderPage()

    expect(await screen.findByText(t.loadFailed)).toBeTruthy()
    expect(screen.queryByText(t.notFound)).toBeNull()
    await user.click(screen.getByRole('button', { name: t.retry }))
    expect(await screen.findByRole('button', { name: '21:00' })).toBeTruthy()
  })
})
