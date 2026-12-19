import { create } from 'zustand'
import * as SecureStore from 'expo-secure-store'
import type { User } from '@opendine/types'

interface AuthState {
  user: User | null
  token: string | null
  hydrated: boolean
  setAuth: (user: User, token: string) => Promise<void>
  clearAuth: () => Promise<void>
  setHydrated: (hydrated: boolean) => void
}

export const useAuthStore = create<AuthState>()((set) => ({
  user: null,
  token: null,
  hydrated: false,
  setAuth: async (user, token) => {
    await SecureStore.setItemAsync('opendine_token', token)
    await SecureStore.setItemAsync('opendine_user', JSON.stringify(user))
    set({ user, token })
  },
  clearAuth: async () => {
    await SecureStore.deleteItemAsync('opendine_token')
    await SecureStore.deleteItemAsync('opendine_user')
    set({ user: null, token: null })
  },
  setHydrated: (hydrated) => set({ hydrated }),
}))

// Rehydrate on app start
export async function rehydrateAuth() {
  try {
    const token = await SecureStore.getItemAsync('opendine_token')
    const userStr = await SecureStore.getItemAsync('opendine_user')
    if (token && userStr) {
      const user = JSON.parse(userStr) as User
      useAuthStore.setState({ user, token })
    }
  } catch {
    // If persisted auth is corrupted, treat as signed out.
    useAuthStore.setState({ user: null, token: null })
  } finally {
    useAuthStore.getState().setHydrated(true)
  }
}
