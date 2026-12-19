'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { LayoutDashboard, Store, Users, LogOut, LifeBuoy, ArrowLeft } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { useRouter } from 'next/navigation'
import { APP_NAME } from '@/lib/siteUrl'
import { LogoMark } from '@/components/layout/Wordmark'
import { useTranslations } from 'next-intl'

const navItems = [
  { href: '/admin',              label: 'Overview',      icon: LayoutDashboard, exact: true },
  { href: '/admin/restaurants',  label: 'Restaurants',   icon: Store },
  { href: '/admin/users',        label: 'Users',         icon: Users },
  { href: '/admin/tickets',      label: 'Support',       icon: LifeBuoy },
]

/** The item whose href is the longest match for the path, so a nested route
 * lights only its own item. */
function activeHref(pathname: string): string | undefined {
  return navItems
    .filter(({ href, exact }) =>
      exact ? pathname === href : pathname === href || pathname.startsWith(href + '/'),
    )
    .sort((a, b) => b.href.length - a.href.length)[0]?.href
}

export function AdminSidebar() {
  const pathname = usePathname()
  const t = useTranslations('nav')
  const { user, clearAuth } = useAuthStore()
  const router = useRouter()

  async function handleLogout() {
    try { await api.post('/auth/logout') } catch { /* ignore */ }
    clearAuth()
    router.push('/login')
  }

  const current = activeHref(pathname)

  const initials = user?.full_name
    ? user.full_name.split(' ').map((n: string) => n[0]).join('').slice(0, 2).toUpperCase()
    : 'A'

  return (
    <aside
      style={{
        width: 220,
        background: 'var(--night)',
        borderInlineEnd: '.5px solid rgba(116,80,168,.18)',
      }}
      className="flex flex-shrink-0 flex-col overflow-hidden"
    >
      {/* Brand */}
      <div
        className="flex flex-shrink-0 items-center gap-2.5 px-3.5 pb-4 pt-[18px]"
        style={{ borderBottom: '.5px solid rgba(255,255,255,.08)' }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <LogoMark className="h-[22px] w-[22px] flex-shrink-0" />
        <span className="flex-1 text-[14.5px] font-semibold text-white">{APP_NAME}</span>
        <span
          className="rounded-full px-[7px] py-0.5 text-[9.5px] tracking-[.10em]"
          style={{
            fontFamily: 'var(--font-mono)',
            background: 'color-mix(in oklab, var(--accent) 22%, transparent)',
            color: 'var(--accent-2)',
          }}
        >
          ADMIN
        </span>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto px-3.5 pt-3">
        <p
          className="mb-1.5 px-1.5 text-[9.5px] font-medium uppercase tracking-[.18em]"
          style={{ color: 'rgba(255,255,255,.28)', fontFamily: 'var(--font-mono)' }}
        >
          Panel
        </p>

        {navItems.map(({ href, label, icon: Icon }) => {
          const active = href === current
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                'relative mb-0.5 flex items-center gap-2.5 overflow-hidden rounded-[9px] px-2.5 py-2.5 text-[13.5px] transition-all duration-[180ms]',
                active ? 'text-white' : 'text-white/55 hover:text-white/90',
              )}
              style={{
                background: active
                  ? 'color-mix(in oklab, var(--accent) 18%, transparent)'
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
                  style={{ background: 'var(--accent-2)' }}
                />
              )}
              <Icon className="h-[15px] w-[15px] flex-shrink-0 opacity-75" />
              <span className="flex-1 whitespace-nowrap">{label}</span>
            </Link>
          )
        })}
      </nav>

      {/* User row */}
      <div
        className="flex-shrink-0 px-3.5 pb-[18px] pt-3"
        style={{ borderTop: '.5px solid rgba(255,255,255,.06)' }}
      >
        <Link
          href="/dashboard"
          className="mb-2 flex items-center gap-2 rounded-[9px] px-2.5 py-2 text-[12.5px] transition-colors"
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
          <ArrowLeft className="h-3.5 w-3.5 rtl:rotate-180" />
          {t('backToDashboard')}
        </Link>

        <div className="flex items-center gap-2.5 px-1 py-1.5">
          <span
            className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full text-[11px] font-bold text-white"
            style={{ background: 'linear-gradient(140deg, var(--accent-2), var(--accent))' }}
          >
            {initials}
          </span>
          <div className="min-w-0 flex-1">
            <p
              className="truncate text-[13px] font-medium"
              style={{ color: 'rgba(255,255,255,.85)' }}
            >
              {user?.email}
            </p>
            <p
              className="text-[11px]"
              style={{ color: 'rgba(255,255,255,.4)', fontFamily: 'var(--font-mono)' }}
            >
              Platform Admin
            </p>
          </div>
        </div>

        <button
          onClick={handleLogout}
          className="mt-1 flex w-full items-center gap-2 rounded-[9px] px-2.5 py-2 text-[12.5px] transition-colors"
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
      </div>
    </aside>
  )
}

