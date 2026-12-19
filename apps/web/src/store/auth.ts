import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { User } from '@opendine/types'

interface AuthState {
  user: User | null
  setAuth: (user: User) => void
  clearAuth: () => void
  isAuthenticated: () => boolean
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      setAuth: (user) => set({ user }),
      clearAuth: () => {
        set({ user: null })
      },
      isAuthenticated: () => !!get().user,
    }),
    {
      name: 'opendine_auth',
      partialize: (state) => ({ user: state.user }),
    }
  )
)
