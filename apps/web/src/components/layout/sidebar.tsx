'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  LayoutDashboard,
  CalendarDays,
  Armchair,
  Clock,
  Rows4,
  Settings,
  BarChart3,
  LogOut,
  Users,
  User,
  Star,
  MessageCircle,
  LifeBuoy,
  X,
  ShoppingBag,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { useRouter } from 'next/navigation'
import { useTranslations } from 'next-intl'
import { LanguageSwitcher } from '@/components/ui/LanguageSwitcher'
import { useQuery } from '@tanstack/react-query'
import type { Restaurant } from '@opendine/types'
import { useState } from 'react'
import { APP_NAME } from '@/lib/siteUrl'
import { LogoMark } from '@/components/layout/Wordmark'

interface SidebarProps {
  isOpen?: boolean
  onClose?: () => void
}

export function Sidebar({ isOpen = false, onClose }: SidebarProps) {
  const pathname = usePathname()
  const { user, clearAuth } = useAuthStore()
  const router = useRouter()
  const t = useTranslations('nav')
  const [collapsed, setCollapsed] = useState(false)

  // Same query and key as the panel guard in LayoutShell, so this is a cache read.
  const { data: ownRestaurants } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants'],
    queryFn: () => api.get('/restaurants/me').then(r => r.data),
    enabled: user?.role === 'restaurant_admin',
    staleTime: 60_000,
  })
  const hasTakeaway = ownRestaurants?.some(r => r.restaurant_type === 'takeaway') ?? false

  const primaryNav = [
    { href: '/dashboard',    label: t('dashboard'),    icon: LayoutDashboard },
    { href: '/reservations', label: t('reservations'), icon: CalendarDays },
    { href: '/host-board',   label: t('hostBoard'),    icon: Rows4 },
    { href: '/analytics',    label: t('analytics'),    icon: BarChart3 },
    { href: '/waitlist',     label: t('waitlist'),     icon: Clock },
    { href: '/customers',    label: t('customers'),    icon: Users },
    { href: '/whatsapp',     label: t('whatsapp'),     icon: MessageCircle },
    { href: '/reviews',      label: t('reviews'),      icon: Star },
    { href: '/tables',       label: t('tables'),       icon: Armchair },
    { href: '/staff',         label: t('staff'),         icon: User },
    // Takeaway is its own product with its own panel. Its menu and order
    // screens used to be duplicated here; an owner with BOTH products gets a
    // link across instead, and a reservations-only owner sees no takeaway at all.
    ...(hasTakeaway
      ? [{ href: '/takeaway/dashboard', label: t('switchToTakeaway'), icon: ShoppingBag }]
      : []),
  ]

  const settingsNav = [
    { href: '/settings', label: t('settings'), icon: Settings },
    { href: '/support',  label: t('support'),  icon: LifeBuoy },
  ]

  async function handleLogout() {
    try { await api.post('/auth/logout') } catch { /* ignore */ }
    clearAuth()
    router.push('/login')
  }

  const initials = user?.full_name
    ? user.full_name.split(' ').map((n: string) => n[0]).join('').slice(0, 2).toUpperCase()
    : 'U'

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 md:hidden"
          onClick={onClose}
          aria-hidden
        />
      )}

      <aside
        style={{
          width: collapsed ? 56 : 232,
          background: 'var(--night)',
          borderInlineEnd: '.5px solid rgba(255,255,255,.05)',
          transition: 'width .3s cubic-bezier(.2,.8,.2,1)',
        }}
        className={cn(
          'flex h-full flex-col overflow-hidden z-50 flex-shrink-0',
          // Mobile: fixed slide-in
          'fixed inset-y-0 start-0 md:static',
          // Closed drawer sits off the start edge. translateX is physical, so RTL
          // uses the opposite sign, and only below md where the drawer is fixed.
          isOpen ? 'translate-x-0' : '-translate-x-full rtl:max-md:translate-x-full md:translate-x-0',
          'transition-transform duration-300 md:transition-none',
        )}
      >
        {/* Brand */}
        <div
          className="flex flex-shrink-0 cursor-pointer items-center gap-2.5 overflow-hidden px-3.5 pb-4 pt-[18px]"
          style={{ borderBottom: '.5px solid rgba(255,255,255,.08)' }}
          onClick={() => setCollapsed(c => !c)}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <LogoMark className="h-[22px] w-[22px] flex-shrink-0" />
          {!collapsed && (
            <>
              <span className="flex-1 whitespace-nowrap text-[14.5px] font-semibold text-white">
                {APP_NAME}
              </span>
              {/* Mobile close */}
              <button
                onClick={e => { e.stopPropagation(); onClose?.() }}
                className="flex h-7 w-7 items-center justify-center rounded-md text-white/40 hover:text-white/80 md:hidden"
              >
                <X className="h-4 w-4" />
              </button>
            </>
          )}
        </div>

        {/* Nav */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden px-3.5 py-2.5">
          {/* Section label */}
          {!collapsed && (
            <p
              className="mb-1.5 mt-3.5 px-1.5 text-[9.5px] font-medium uppercase tracking-[.18em]"
              style={{ color: 'rgba(255,255,255,.28)', fontFamily: 'var(--font-mono)' }}
            >
              {t('sectionMain')}
            </p>
          )}

          {primaryNav.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(href + '/')
            return (
              <Link
                key={href}
                href={href}
                onClick={onClose}
                title={collapsed ? label : undefined}
                className={cn(
                  'relative mb-0.5 flex items-center gap-2.5 overflow-hidden rounded-[9px] px-2.5 py-2.5 text-[13.5px] transition-all duration-[180ms]',
                  active
                    ? 'text-white'
                    : 'text-white/55 hover:text-white/90',
                )}
                style={{
                  background: active
                    ? 'color-mix(in oklab, var(--accent) 15%, transparent)'
                    : undefined,
                }}
                onMouseEnter={e => {
                  if (!active) (e.currentTarget as HTMLElement).style.background = 'rgba(255,255,255,.07)'
                }}
                onMouseLeave={e => {
                  if (!active) (e.currentTarget as HTMLElement).style.background = ''
                }}
              >
                {/* Active left bar */}
                {active && (
                  <span
                    className="absolute start-0 top-1.5 bottom-1.5 w-[2.5px] rounded-e-[2px]"
                    style={{ background: 'var(--accent)' }}
                  />
                )}
                <Icon className="h-4 w-4 flex-shrink-0 opacity-80" />
                {!collapsed && (
                  <>
                    <span className="flex-1 whitespace-nowrap">{label}</span>
                  </>
                )}
              </Link>
            )
          })}

          {!collapsed && (
            <p
              className="mb-1.5 mt-3.5 px-1.5 text-[9.5px] font-medium uppercase tracking-[.18em]"
              style={{ color: 'rgba(255,255,255,.28)', fontFamily: 'var(--font-mono)' }}
            >
              {t('sectionSettings')}
            </p>
          )}

          {settingsNav.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(href + '/')
            return (
              <Link
                key={href}
                href={href}
                onClick={onClose}
                title={collapsed ? label : undefined}
                className={cn(
                  'relative mb-0.5 flex items-center gap-2.5 overflow-hidden rounded-[9px] px-2.5 py-2.5 text-[13.5px] transition-all duration-[180ms]',
                  active ? 'text-white' : 'text-white/55 hover:text-white/90',
                )}
                style={{
                  background: active
                    ? 'color-mix(in oklab, var(--accent) 15%, transparent)'
                    : undefined,
                }}
                onMouseEnter={e => {
                  if (!active) (e.currentTarget as HTMLElement).style.background = 'rgba(255,255,255,.07)'
                }}
                onMouseLeave={e => {
                  if (!active) (e.currentTarget as HTMLElement).style.background = ''
                }}
              >
                {active && (
                  <span
                    className="absolute start-0 top-1.5 bottom-1.5 w-[2.5px] rounded-e-[2px]"
                    style={{ background: 'var(--accent)' }}
                  />
                )}
                <Icon className="h-4 w-4 flex-shrink-0 opacity-80" />
                {!collapsed && <span className="whitespace-nowrap">{label}</span>}
              </Link>
            )
          })}
        </div>

        {/* User row */}
        <div
          className="flex-shrink-0 px-3.5 pb-[18px] pt-3"
          style={{ borderTop: '.5px solid rgba(255,255,255,.06)' }}
        >
          <div className="flex items-center gap-2.5 px-1 py-1.5">
            {/* Gradient avatar */}
            <span
              className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full text-[11px] font-bold text-white"
              style={{ background: 'linear-gradient(140deg, var(--accent-2), var(--accent))' }}
            >
              {initials}
            </span>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p
                  className="truncate text-[13px] font-medium"
                  style={{ color: 'rgba(255,255,255,.85)' }}
                >
                  {user?.full_name || user?.email}
                </p>
                <p
                  className="truncate text-[11px]"
                  style={{ color: 'rgba(255,255,255,.4)', fontFamily: 'var(--font-mono)' }}
                >
                  {user?.email}
                </p>
              </div>
            )}
          </div>
          {!collapsed && (
            <div className="mt-2 flex items-center gap-2">
              <button
                onClick={handleLogout}
                className="flex flex-1 items-center gap-2 rounded-[9px] px-2.5 py-2 text-[12.5px] transition-colors duration-150"
                style={{ color: 'rgba(255,255,255,.45)' }}
                onMouseEnter={e => {
                  (e.currentTarget as HTMLElement).style.background = 'rgba(255,255,255,.07)'
                  ;(e.currentTarget as HTMLElement).style.color = 'rgba(255,255,255,.85)'
                }}
                onMouseLeave={e => {
                  (e.currentTarget as HTMLElement).style.background = ''
                  ;(e.currentTarget as HTMLElement).style.color = 'rgba(255,255,255,.45)'
                }}
              >
                <LogOut className="h-3.5 w-3.5" />
                {t('signOut')}
              </button>
              <LanguageSwitcher />
            </div>
          )}
        </div>
      </aside>
    </>
  )
}

