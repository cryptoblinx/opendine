import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'

import { SUPPORTED_LOCALES } from '@/i18n/locales'
import { getErrorMessage } from './api'
import { FALLBACK_ERRORS, fallbackError } from './errorMessages'

const messagesDir = fileURLToPath(new URL('../../messages/', import.meta.url))
const catalog = (locale: string) => JSON.parse(readFileSync(`${messagesDir}${locale}.json`, 'utf8'))

function unreachable(): AxiosError {
  const config = { url: '/reservations', headers: {} } as InternalAxiosRequestConfig
  return new AxiosError('Network Error', 'ERR_NETWORK', config)
}

function serverError(): AxiosError {
  const config = { url: '/reservations', headers: {} } as InternalAxiosRequestConfig
  const response = { status: 500, data: 'Internal Server Error', statusText: '', headers: {}, config } as AxiosResponse
  return new AxiosError('Request failed with status code 500', 'ERR_BAD_RESPONSE', config, undefined, response)
}

describe('the fallback error texts', () => {
  // api.ts cannot call useTranslations, so it keeps its own copy: it must say
  // exactly what the catalogs say, in every language.
  it.each([...SUPPORTED_LOCALES])('match the %s catalog', (locale) => {
    expect(FALLBACK_ERRORS[locale]).toEqual(catalog(locale).errors)
  })

  it('fall back to Spanish for an unknown language', () => {
    expect(fallbackError('network', 'xx')).toBe(catalog('es').errors.network)
  })
})

describe('getErrorMessage', () => {
  it('never shows the API address or an env variable when the API is unreachable', () => {
    const message = getErrorMessage(unreachable())

    expect(message).toBe(catalog('es').errors.network)
    expect(message).not.toMatch(/https?:|localhost|NEXT_PUBLIC|API/)
  })

  it('shows a plain message, not axios English, for a server error', () => {
    expect(getErrorMessage(serverError())).toBe(catalog('es').errors.failed)
  })
})
