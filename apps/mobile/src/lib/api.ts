import axios, { AxiosError } from 'axios'
import * as SecureStore from 'expo-secure-store'
import { useAuthStore } from '@/store/auth'
import { t } from '@/i18n'

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000'

export const api = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 10000,
})

api.interceptors.request.use(async (config) => {
  const token = await SecureStore.getItemAsync('opendine_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error instanceof AxiosError && error.response?.status === 401) {
      await SecureStore.deleteItemAsync('opendine_token')
      await SecureStore.deleteItemAsync('opendine_user')
      useAuthStore.setState({ user: null, token: null })
    }
    return Promise.reject(error)
  }
)

export function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const first = detail[0]
      if (first?.msg && typeof first.msg === 'string') return first.msg
    }
  }
  if (error instanceof Error) return error.message
  return t('common.unexpectedError')
}
