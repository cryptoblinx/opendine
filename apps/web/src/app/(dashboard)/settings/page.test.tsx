// @vitest-environment jsdom
// The tax id is optional and free-form; the widget embed carries the restaurant language.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import en from '../../../../messages/en.json'
import SettingsPage from './page'

const { get, patch } = vi.hoisted(() => ({ get: vi.fn(), patch: vi.fn() }))
vi.mock('@/lib/api', () => ({ api: { get, patch }, getErrorMessage: () => 'error' }))
vi.mock('@/store/auth', () => ({
  useAuthStore: (select: (s: unknown) => unknown) => select({ user: { id: 'u1', role: 'restaurant_admin' } }),
}))
vi.mock('@/hooks/use-toast', () => ({ toast: vi.fn() }))
vi.mock('@/components/hours-editor', () => ({ HoursEditor: () => null }))

const RESTAURANT = {
  id: 'r1',
  name: 'Example Bistro',
  slug: 'example-bistro',
  tax_id: null,
  restaurant_type: 'reservations',
  default_locale: 'fr',
}

function renderPage() {
  get.mockResolvedValue({ data: [RESTAURANT] })
  patch.mockResolvedValue({ data: {} })
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
        <SettingsPage />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  )
}

async function typeTaxId(value: string) {
  const input = (await screen.findByLabelText(en.settings.taxId)) as HTMLInputElement
  fireEvent.change(input, { target: { value } })
  fireEvent.submit(input.closest('form')!)
}

describe('restaurant settings', () => {
  beforeEach(() => vi.clearAllMocks())
  afterEach(cleanup)

  it('saves a tax id in its canonical form', async () => {
    renderPage()
    await typeTaxId('b-12.345 674')
    await waitFor(() => expect(patch).toHaveBeenCalled())
    expect(patch.mock.calls[0][1].tax_id).toBe('B12345674')
  })

  it('blocks a tax id the API would refuse', async () => {
    renderPage()
    await typeTaxId('#')
    expect(await screen.findByText(en.settings.taxIdInvalid)).toBeTruthy()
    expect(patch).not.toHaveBeenCalled()
  })

  it('embeds the widget in the restaurant language', async () => {
    const { container } = renderPage()
    await screen.findByLabelText(en.settings.taxId)
    const code = container.querySelector('pre')!.textContent!
    expect(code).toMatch(/src="[^"]*\/book\/example-bistro\?lang=fr"/)
    const preview = screen.getByText(/\/book\/example-bistro ↗/).closest('a')!
    expect(preview.getAttribute('href')).toBe('/book/example-bistro')
  })
})
