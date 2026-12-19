'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import Link from 'next/link'
import { Menu, Plus, Bell, Search } from 'lucide-react'
import { useTranslations, useLocale } from 'next-intl'
import { useAuthStore } from '@/store/auth'
import { Sidebar } from '@/components/layout/sidebar'
import { LocaleSwitcher } from '@/components/LocaleSwitcher'
import { api } from '@/lib/api'
import {
  belongsOnOwnerDashboard,
  homeRouteForRole,
  reservationsPanelRedirect,
  staffHomeRoute,
  type StaffMembership,
} from '@/lib/postAuthRoute'
import type { Restaurant } from '@opendine/types'
import { APP_NAME } from '@/lib/siteUrl'

function useNow() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 60_000)
    return () => clearInterval(id)
  }, [])
  return now
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, user } = useAuthStore()
  const router = useRouter()
  const t = useTranslations('common')
  const tNav = useTranslations('nav')
  const locale = useLocale()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [mounted, setMounted] = useState(false)
  const now = useNow()

  useEffect(() => { setMounted(true) }, [])

  // Reservations and takeaway are separate products with separate panels. An
  // owner without a reservations restaurant does not belong here: a
  // takeaway-only owner used to get this whole UI wrapped around their bar.
  // Staff own no restaurant, so they are not checked.
  const isOwner = user?.role === 'restaurant_admin'
  const { data: ownRestaurants, isPending: resolvingProduct } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants'],
    queryFn: () => api.get('/restaurants/me').then(r => r.data),
    enabled: mounted && isAuthenticated() && isOwner,
    retry: false,
    staleTime: 60_000,
  })
  const wrongPanel = isOwner ? reservationsPanelRedirect(ownRestaurants) : null

  useEffect(() => {
    if (mounted && wrongPanel) router.replace(wrongPanel)
  }, [mounted, wrongPanel, router])

  // Only managers run the panel; other staff clock in and out on their own
  // page. The API refuses them the panel either way; this
  // sends them where their buttons are instead of to a panel full of errors.
  const isStaff = user?.role === 'restaurant_staff'
  const { data: memberships, isPending: resolvingStaff } = useQuery<StaffMembership[]>({
    queryKey: ['staff-memberships', user?.id],
    queryFn: () => api.get('/staff/me/memberships').then(r => r.data),
    enabled: mounted && isAuthenticated() && isStaff,
    retry: false,
    staleTime: 60_000,
  })
  const staffHome = isStaff ? staffHomeRoute(memberships) : null
  const staffElsewhere = staffHome !== null && staffHome !== '/dashboard'

  useEffect(() => {
    if (mounted && staffElsewhere && staffHome) router.replace(staffHome)
  }, [mounted, staffElsewhere, staffHome, router])

  useEffect(() => {
    if (!mounted) return
    if (!isAuthenticated()) {
      router.replace('/login')
    } else if (user && !belongsOnOwnerDashboard(user.role)) {
      router.replace(homeRouteForRole(user.role) ?? '/login')
    }
  }, [mounted, isAuthenticated, user, router])

  // Return null on server AND first client paint so HTML matches
  const isOutsider = !!user && !belongsOnOwnerDashboard(user.role)
  if (!mounted || !isAuthenticated() || isOutsider) return null
  // Held back, not rendered-then-yanked, so the wrong panel never flashes.
  if (isOwner && (resolvingProduct || wrongPanel)) return null
  if (isStaff && (resolvingStaff || staffElsewhere)) return null

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      <div className="flex flex-1 overflow-hidden">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <main className="flex-1 overflow-y-auto" style={{ background: 'var(--bg)' }}>
        {/* Sticky topbar — hamburger on mobile, actions on desktop */}
        <div
          className="sticky top-0 z-30 flex h-[52px] flex-shrink-0 items-center justify-between gap-3 px-5"
          style={{ background: 'var(--paper)', borderBottom: '.5px solid var(--line)' }}
        >
          {/* Left: hamburger (mobile) + brand (mobile) */}
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setSidebarOpen(true)}
              className="flex h-8 w-8 items-center justify-center rounded-[8px] transition-colors md:hidden"
              style={{ color: 'var(--ink-3)' }}
              onMouseEnter={e => { (e.currentTarget as HTMLElement).style.background = 'var(--line-2)' }}
              onMouseLeave={e => { (e.currentTarget as HTMLElement).style.background = '' }}
              aria-label={t('openMenu')}
            >
              <Menu className="h-4 w-4" />
            </button>
            {/* Brand mark (mobile only) */}
            <div className="flex items-center gap-2 md:hidden">
              <span
                className="h-[20px] w-[20px] flex-shrink-0 rounded-[5px]"
                style={{ background: 'radial-gradient(ellipse at 30% 30%, var(--accent-2), var(--accent) 70%)' }}
              />
              <span className="text-[14px] font-semibold" style={{ color: 'var(--ink)' }}>{APP_NAME}</span>
            </div>
          </div>

          {/* Right: date + icons + CTA */}
          <div className="flex items-center gap-2">
            {/* Live date — mono, desktop only */}
            <span
              className="hidden md:block text-[11.5px] tracking-[.04em] tabular-nums"
              style={{ color: 'var(--ink-3)', fontFamily: 'var(--font-mono)' }}
            >
              {now.toLocaleDateString(locale, { weekday: 'short', day: 'numeric', month: 'short' }).toUpperCase()}
            </span>

            {/* Search */}
            <button
              className="flex h-8 w-8 items-center justify-center rounded-[8px] transition-colors"
              style={{ color: 'var(--ink-3)' }}
              onMouseEnter={e => { (e.currentTarget as HTMLElement).style.background = 'var(--line-2)' }}
              onMouseLeave={e => { (e.currentTarget as HTMLElement).style.background = '' }}
              aria-label={t('search')}
            >
              <Search className="h-4 w-4" />
            </button>

            {/* Bell */}
            <button
              className="flex h-8 w-8 items-center justify-center rounded-[8px] transition-colors"
              style={{ color: 'var(--ink-3)' }}
              onMouseEnter={e => { (e.currentTarget as HTMLElement).style.background = 'var(--line-2)' }}
              onMouseLeave={e => { (e.currentTarget as HTMLElement).style.background = '' }}
              aria-label={t('notifications')}
            >
              <Bell className="h-4 w-4" />
            </button>

            {/* Locale switcher */}
            <LocaleSwitcher variant="dark" />

            {/* CTA */}
            <Link
              href="/reservations"
              className="flex items-center gap-1.5 rounded-[9px] px-3 py-1.5 text-[13px] font-medium text-white transition-all hover:-translate-y-px"
              style={{
                background: 'var(--accent)',
                boxShadow: '0 1px 0 rgba(255,255,255,.18) inset, 0 4px 12px -6px color-mix(in oklab, var(--accent) 60%, transparent)',
              }}
            >
              <Plus className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">{tNav('newReservation')}</span>
            </Link>
          </div>
        </div>

        <div className="mx-auto max-w-7xl p-6">{children}</div>
      </main>
      </div>
    </div>
  )
}
