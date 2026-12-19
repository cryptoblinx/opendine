'use client'

import { useEffect, useState } from 'react'
import { useRouter, usePathname } from 'next/navigation'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { Home, ChefHat, Package, Settings, QrCode } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { api } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { APP_NAME } from '@/lib/siteUrl'
import type { Restaurant } from '@opendine/types'

export default function TakeawayDashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const pathname = usePathname()
  const t = useTranslations('takeaway')
  const [mounted, setMounted] = useState(false)
  const isAuthenticated = useAuthStore(state => state.isAuthenticated)
  const user = useAuthStore(state => state.user)

  // Being signed in is not enough to be in the right product. This shell and
  // its header used to read the UNFILTERED /restaurants/me and take [0], so an
  // owner with only a reservations restaurant got a takeaway dashboard carrying
  // that restaurant's name, above widgets whose every request 404'd. The page
  // looked functional and held nothing.
  const {
    data: takeawayBars,
    isPending: resolvingProduct,
    isError: productCheckFailed,
  } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'takeaway'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'takeaway' } })
        .then(r => r.data),
    retry: false,
    staleTime: 60_000,
  })

  // Owners of BOTH products get a link across to the reservations panel. Same
  // key as the reservations panel guard, so switching back is a cache hit.
  const { data: ownRestaurants } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants'],
    queryFn: () => api.get('/restaurants/me').then(r => r.data),
    retry: false,
    staleTime: 60_000,
  })
  const hasReservations =
    ownRestaurants?.some(r => r.restaurant_type === 'reservations') ?? false

  // Only an answered request counts as "no bar". A failed one must not evict a
  // legitimate owner from their dashboard over a dropped connection, so an
  // error leaves the shell up and the widgets below report their own trouble.
  const hasNoTakeawayBar =
    !resolvingProduct && !productCheckFailed && (takeawayBars?.length ?? 0) === 0

  useEffect(() => { setMounted(true) }, [])

  useEffect(() => {
    if (!mounted) return
    if (!isAuthenticated()) router.replace('/takeaway/signup')
  }, [mounted, isAuthenticated, router])

  useEffect(() => {
    if (!mounted || !isAuthenticated()) return
    // /dashboard is terminal for this redirect: it has no redirect of its own,
    // so there is no ping-pong between the two products.
    if (hasNoTakeawayBar) router.replace('/dashboard')
  }, [mounted, isAuthenticated, hasNoTakeawayBar, router])

  if (!mounted || !isAuthenticated()) return null
  // Held back rather than rendered-then-yanked: showing the bar chrome for a
  // frame before redirecting is how the empty dashboard read as real.
  if (resolvingProduct || hasNoTakeawayBar) return null

  const tabs = [
    { href: '/takeaway/dashboard', label: t('tabHome'), icon: Home },
    { href: '/takeaway/dashboard/menu', label: t('tabMenu'), icon: ChefHat },
    { href: '/takeaway/dashboard/orders', label: t('tabOrders'), icon: Package },
    { href: '/takeaway/dashboard/qr', label: 'QR', icon: QrCode },
    { href: '/takeaway/dashboard/settings', label: t('tabSettings'), icon: Settings },
  ]

  const isActive = (href: string) =>
    href === '/takeaway/dashboard' ? pathname === href : pathname.startsWith(href)

  const displayName = user?.full_name?.split(' ')[0] ?? t('myBar')
  const initials = user?.full_name?.slice(0, 2).toUpperCase() ?? '--'


  return (
    <div className="min-h-screen bg-[#F9F5F0] flex flex-col max-w-lg mx-auto">
      {/* Topbar */}
      <div className="sticky top-0 z-30 bg-white border-b border-stone-100 px-4 h-14 flex items-center justify-between">
        <span className="text-xl font-bold text-orange-500">{APP_NAME}</span>
        <span className="text-sm font-medium text-stone-700">{displayName}</span>
        <div className="w-8 h-8 rounded-full bg-orange-100 flex items-center justify-center text-xs font-bold text-orange-700">
          {initials}
        </div>
      </div>

      {hasReservations && (
        <Link
          href="/dashboard"
          className="bg-white border-b border-stone-100 px-4 py-1.5 text-xs font-medium text-stone-500 hover:text-orange-500 transition-colors"
        >
          ← {t('switchToReservations')}
        </Link>
      )}

      {/* Page content */}
      <main className="flex-1 overflow-y-auto pb-20">
        {children}
      </main>

      {/* Bottom tab bar */}
      <div className="fixed bottom-0 left-1/2 -translate-x-1/2 w-full max-w-lg bg-white border-t border-stone-100 flex z-30">
        {tabs.map(({ href, label, icon: Icon }) => {
          const active = isActive(href)
          return (
            <Link
              key={href}
              href={href}
              className="flex-1 flex flex-col items-center justify-center gap-0.5 py-2"
            >
              <Icon
                size={22}
                className={active ? 'text-orange-500' : 'text-stone-400'}
              />
              <span className={`text-[10px] ${active ? 'text-orange-500 font-semibold' : 'text-stone-400'}`}>
                {label}
              </span>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
