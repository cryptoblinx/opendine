'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, getErrorMessage } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { toast } from '@/hooks/use-toast'
import type { Review, Restaurant } from '@opendine/types'
import { useTranslations } from 'next-intl'

// ─── Helpers ──────────────────────────────────────────────────────────────────

function StarRating({ rating, size = 'sm' }: { rating: number; size?: 'sm' | 'lg' }) {
  const t = useTranslations('reviews')
  const s = size === 'lg' ? 'text-xl' : 'text-sm'
  return (
    <span className={`${s} leading-none`} aria-label={t('starsAria', { rating })}>
      {Array.from({ length: 5 }, (_, i) => (
        <span key={i} className={i < rating ? 'text-amber-400' : 'text-stone-200'}>★</span>
      ))}
    </span>
  )
}

function formatReviewDate(d: string) {
  return new Date(d).toLocaleDateString(undefined, {
    day: 'numeric', month: 'short', year: 'numeric',
  })
}

interface ReviewStats {
  average: number
  count: number
  distribution: Record<number, number>
}

// ─── Component ────────────────────────────────────────────────────────────────

export default function ReviewsPage() {
  const t = useTranslations('reviews')
  const qc = useQueryClient()
  const [filter, setFilter] = useState<'all' | 'visible' | 'hidden'>('all')

  // 1. Get my restaurant
  const { data: restaurants } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
  })
  const restaurant = restaurants?.[0]

  // 2. All reviews (including hidden) for management
  const { data: reviews = [], isLoading } = useQuery<Review[]>({
    queryKey: ['restaurant-reviews-all', restaurant?.id],
    queryFn: () =>
      api.get(`/restaurants/${restaurant!.id}/reviews`, { params: { include_hidden: true } }).then(r => r.data),
    enabled: !!restaurant?.id,
  })

  // 3. Stats
  const { data: stats } = useQuery<ReviewStats>({
    queryKey: ['restaurant-review-stats', restaurant?.id],
    queryFn: () => api.get(`/restaurants/${restaurant!.id}/reviews/stats`).then(r => r.data),
    enabled: !!restaurant?.id,
  })

  // 4. Toggle visibility mutation
  const { mutate: toggleVisibility } = useMutation({
    mutationFn: ({ reviewId, visible }: { reviewId: string; visible: boolean }) =>
      api.patch(`/reviews/${reviewId}`, { is_visible: visible }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['restaurant-reviews-all', restaurant?.id] })
      qc.invalidateQueries({ queryKey: ['restaurant-review-stats', restaurant?.id] })
      toast({ title: t('updated') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  // ── Filter reviews ───────────────────────────────────────────────────────
  const filtered = reviews.filter(r => {
    if (filter === 'visible') return r.is_visible
    if (filter === 'hidden') return !r.is_visible
    return true
  })

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </div>

      {/* Stats row */}
      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {/* Average */}
          <Card>
            <CardContent className="pt-5 flex items-center gap-4">
              <div>
                <p className="text-xs text-muted-foreground uppercase tracking-wider">{t('average')}</p>
                <p className="text-4xl font-bold mt-1">{stats.average || '—'}</p>
              </div>
              <div className="space-y-0.5">
                <StarRating rating={Math.round(stats.average)} size="lg" />
                <p className="text-xs text-muted-foreground">{t('reviewCount', { count: stats.count })}</p>
              </div>
            </CardContent>
          </Card>

          {/* Distribution */}
          <Card className="sm:col-span-2">
            <CardContent className="pt-5 space-y-1.5">
              <p className="text-xs text-muted-foreground uppercase tracking-wider mb-2">{t('distribution')}</p>
              {[5, 4, 3, 2, 1].map(star => {
                const count = stats.distribution[star] ?? 0
                const pct = stats.count > 0 ? Math.round((count / stats.count) * 100) : 0
                return (
                  <div key={star} className="flex items-center gap-2 text-xs">
                    <span className="w-4 text-end text-stone-500">{star}</span>
                    <span className="text-amber-400 text-xs">★</span>
                    <div className="flex-1 bg-stone-100 rounded-full h-2 overflow-hidden">
                      <div
                        className="h-2 rounded-full bg-amber-400 transition-all"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <span className="w-8 text-end text-stone-500">{count}</span>
                  </div>
                )
              })}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Review list */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <CardTitle>{t('allReviews')}</CardTitle>
              <CardDescription className="mt-1">
                {t('filteredCount', { shown: filtered.length, count: reviews.length })}
              </CardDescription>
            </div>
            {/* Filter tabs */}
            <div className="flex gap-1 rounded-lg border p-1 text-sm">
              {(['all', 'visible', 'hidden'] as const).map(f => (
                <button
                  key={f}
                  onClick={() => setFilter(f)}
                  className={`px-3 py-1 rounded-md transition-colors font-medium ${
                    filter === f
                      ? 'bg-primary text-primary-foreground'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {f === 'all' ? t('filterAll') : f === 'visible' ? t('filterVisible') : t('filterHidden')}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 p-4">
          {isLoading ? (
            <p className="text-center text-muted-foreground py-8 text-sm">{t('loading')}</p>
          ) : filtered.length === 0 ? (
            <p className="text-center text-muted-foreground py-8 text-sm">
              {filter === 'hidden' ? t('noHiddenReviews') : t('noReviewsYet')}
            </p>
          ) : (
            filtered.map(review => (
              <div
                key={review.id}
                className={`rounded-xl border p-4 space-y-2 transition-colors ${
                  review.is_visible ? 'bg-white border-stone-200' : 'bg-stone-50 border-stone-100 opacity-70'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <StarRating rating={review.rating} />
                      <span className="text-xs text-muted-foreground">
                        {formatReviewDate(review.created_at)}
                      </span>
                      {!review.is_visible && (
                        <Badge variant="secondary" className="text-[10px] py-0 px-1.5">{t('hiddenBadge')}</Badge>
                      )}
                    </div>
                    {review.comment ? (
                      <p className="text-sm text-stone-700 leading-relaxed">{review.comment}</p>
                    ) : (
                      <p className="text-sm text-stone-400 italic">{t('noComment')}</p>
                    )}
                  </div>

                  <Button
                    size="sm"
                    variant={review.is_visible ? 'outline' : 'secondary'}
                    className="flex-shrink-0 text-xs h-7"
                    onClick={() => toggleVisibility({ reviewId: review.id, visible: !review.is_visible })}
                  >
                    {review.is_visible ? t('hide') : t('show')}
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  )
}
