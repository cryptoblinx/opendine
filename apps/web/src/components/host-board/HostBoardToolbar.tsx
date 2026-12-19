'use client'

import { CalendarDays, FilterX, ListPlus, UsersRound } from 'lucide-react'
import { useTranslations } from 'next-intl'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { HostBoardServiceWindow, HostService } from './types'

interface HostBoardToolbarProps {
  date: string
  service: HostService
  partySizeFilter: string
  zoneFilter: string
  sections: string[]
  serviceWindows: HostBoardServiceWindow[]
  waitlistCount: number
  onDateChange: (value: string) => void
  onServiceChange: (value: HostService) => void
  onPartySizeChange: (value: string) => void
  onZoneChange: (value: string) => void
  onResetFilters: () => void
  onNewReservation: () => void
  onViewWaitlist: () => void
}

export function HostBoardToolbar({
  date,
  service,
  partySizeFilter,
  zoneFilter,
  sections,
  serviceWindows,
  waitlistCount,
  onDateChange,
  onServiceChange,
  onPartySizeChange,
  onZoneChange,
  onResetFilters,
  onNewReservation,
  onViewWaitlist,
}: HostBoardToolbarProps) {
  const t = useTranslations('hostBoard')

  const zoneLbl = (zone?: string | null) =>
    ({ indoor: t('zoneIndoor'), outdoor: t('zoneOutdoor'), terrace: t('zoneTerrace'), bar: t('zoneBar'), private: t('zonePrivate'), other: t('zoneOther'), __none__: t('zoneNone') } as Record<string, string>)[zone ?? '__none__'] ?? (zone ?? t('zoneNone'))

  const svcLbl = (svc: string) =>
    ({ all: t('serviceAll'), lunch: t('serviceLunch'), dinner: t('serviceDinner') } as Record<string, string>)[svc] ?? t('serviceNone')

  return (
    <div className="rounded-xl border bg-card p-4">
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1fr_1fr_1fr_1fr_auto_auto] xl:items-end">
        <label className="space-y-1">
          <span className="text-xs font-medium text-muted-foreground">{t('toolbarDate')}</span>
          <div className="relative">
            <CalendarDays className="pointer-events-none absolute start-2 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              type="date"
              value={date}
              onChange={(event) => onDateChange(event.target.value)}
              className="ps-8"
            />
          </div>
        </label>

        <label className="space-y-1">
          <span className="text-xs font-medium text-muted-foreground">{t('toolbarService')}</span>
          <select
            value={service}
            onChange={(event) => onServiceChange(event.target.value as HostService)}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <option value="all">{t('toolbarServiceAllDay')}</option>
            {serviceWindows.map((window) => (
              <option key={window.key} value={window.key}>
                {window.key === 'lunch' ? t('toolbarServiceLunch') : t('toolbarServiceDinner')} ({window.start} - {window.end})
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1">
          <span className="text-xs font-medium text-muted-foreground">{t('toolbarPartyFilter')}</span>
          <Input
            type="number"
            min={1}
            max={20}
            value={partySizeFilter}
            onChange={(event) => onPartySizeChange(event.target.value)}
            placeholder={t('toolbarPartySizePlaceholder')}
          />
        </label>

        <label className="space-y-1">
          <span className="text-xs font-medium text-muted-foreground">{t('toolbarZone')}</span>
          <select
            value={zoneFilter}
            onChange={(event) => onZoneChange(event.target.value)}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <option value="">{t('toolbarZoneAll')}</option>
            {sections.map((section) => (
              <option key={section} value={section}>
                {zoneLbl(section)}
              </option>
            ))}
          </select>
        </label>

        <Button onClick={onNewReservation} className="w-full gap-2 xl:w-auto">
          <ListPlus className="h-4 w-4" />
          {t('toolbarNewReservation')}
        </Button>

        <Button variant="outline" onClick={onViewWaitlist} className="w-full gap-2 xl:w-auto">
          <UsersRound className="h-4 w-4" />
          {t('toolbarWaitlist')}
          {waitlistCount > 0 && (
            <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-amber-100 px-1.5 text-[11px] font-semibold text-amber-800">
              {waitlistCount}
            </span>
          )}
        </Button>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        <p className="text-xs text-muted-foreground">
          {t('toolbarActiveContext')}{' '}
          <span className="font-medium text-foreground">{svcLbl(service)}</span>.{' '}
          {t('toolbarHelp')}
        </p>
        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-1.5 text-xs"
          onClick={onResetFilters}
          disabled={!partySizeFilter && !zoneFilter}
        >
          <FilterX className="h-3.5 w-3.5" />
          {t('toolbarClearFilters')}
        </Button>
      </div>
    </div>
  )
}
