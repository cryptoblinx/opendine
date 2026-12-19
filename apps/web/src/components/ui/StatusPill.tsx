'use client'

import { useTranslations } from 'next-intl'
import { cn } from '@/lib/utils'

export type ReservationStatus =
  | 'confirmed'
  | 'pending'
  | 'seated'
  | 'paying'
  | 'completed'
  | 'no_show'
  | 'cancelled'

const STATUS_CLS: Record<ReservationStatus, string> = {
  confirmed: 'bg-[color-mix(in_oklab,var(--green)_12%,var(--paper))] text-[var(--green)]',
  pending:   'bg-[color-mix(in_oklab,var(--amber)_14%,var(--paper))] text-[var(--amber)]',
  seated:    'bg-[color-mix(in_oklab,var(--accent)_12%,var(--paper))] text-[var(--accent)]',
  paying:    'bg-[color-mix(in_oklab,var(--blue)_12%,var(--paper))] text-[var(--blue)]',
  completed: 'bg-[color-mix(in_oklab,var(--ink-3)_10%,var(--paper))] text-[var(--ink-3)]',
  no_show:   'bg-[color-mix(in_oklab,var(--red)_12%,var(--paper))] text-[var(--red)]',
  cancelled: 'bg-[color-mix(in_oklab,var(--ink-3)_10%,var(--paper))] text-[var(--ink-3)]',
}

interface StatusPillProps {
  status: ReservationStatus
  className?: string
}

export function StatusPill({ status, className }: StatusPillProps) {
  const t = useTranslations('status')
  const cls = STATUS_CLS[status]
  if (!cls) return null

  return (
    <span
      className={cn(
        'inline-flex items-center gap-[5px] rounded-full px-2.5 py-1 text-[11.5px] font-medium whitespace-nowrap',
        'transition-[background,color] duration-[250ms]',
        cls,
        className,
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current flex-shrink-0" />
      {t(status)}
    </span>
  )
}
