'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/store/auth'
import { AdminSidebar } from '@/components/layout/admin-sidebar'

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated } = useAuthStore()
  const router = useRouter()
  const [mounted, setMounted] = useState(false)

  useEffect(() => { setMounted(true) }, [])

  useEffect(() => {
    if (!mounted) return
    if (!isAuthenticated()) {
      router.replace('/login')
    } else if (user?.role !== 'platform_admin') {
      router.replace('/dashboard')
    }
  }, [mounted, isAuthenticated, user, router])

  if (!mounted || !isAuthenticated() || user?.role !== 'platform_admin') return null

  return (
    <div className="flex h-screen overflow-hidden" data-theme="admin">
      <AdminSidebar />
      <main className="flex-1 overflow-y-auto" style={{ background: 'var(--bg)' }}>
        <div className="mx-auto max-w-7xl p-6">{children}</div>
      </main>
    </div>
  )
}
