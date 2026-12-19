'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { APP_NAME } from '@/lib/siteUrl'

export function CustomerShell({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, user, clearAuth } = useAuthStore()
  const router = useRouter()
  const [mounted, setMounted] = useState(false)

  useEffect(() => { setMounted(true) }, [])

  useEffect(() => {
    if (!mounted) return
    if (!isAuthenticated()) {
      router.replace('/login')
    }
  }, [mounted, isAuthenticated, router])

  if (!mounted || !isAuthenticated()) return null

  async function handleLogout() {
    try { await api.post('/auth/logout') } catch { /* ignore */ }
    clearAuth()
    router.replace('/')
  }

  return (
    <div className="min-h-screen" style={{ background: '#fafaf9' }}>
      <header
        className="sticky top-0 z-10 flex items-center justify-between border-b bg-white px-5 py-3"
        style={{ borderColor: '#e7e5e4' }}
      >
        <Link href="/" className="text-lg font-bold" style={{ color: '#ea580c' }}>
          {APP_NAME}
        </Link>
        <div className="flex items-center gap-4">
          <span className="hidden text-sm sm:block" style={{ color: '#78716c' }}>
            {user?.full_name}
          </span>
          <button
            onClick={handleLogout}
            className="text-sm font-medium"
            style={{ color: '#ea580c' }}
          >
            Salir
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-2xl px-4 py-8">{children}</main>
    </div>
  )
}
