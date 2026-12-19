'use client'

import { useState } from 'react'
import { useTranslations } from 'next-intl'
import { Shuffle } from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import type { HostService } from './types'

interface AutoAssignBarProps {
  service: HostService
  noShifts: boolean
  pending: boolean
  onRedo: () => void
}

/** What the app's waiter split shows on the host board, for restaurants that have it. */
export function AutoAssignBar({ service, noShifts, pending, onRedo }: AutoAssignBarProps) {
  const t = useTranslations('hostBoard')
  const [confirmOpen, setConfirmOpen] = useState(false)

  if (service === 'all') {
    return <p className="text-xs text-muted-foreground">{t('autoAssignPickService')}</p>
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className={`text-xs ${noShifts ? 'text-amber-700' : 'text-muted-foreground'}`}>
        {noShifts ? t('autoAssignNoShifts') : t('autoAssignHint')}
      </p>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={pending}
        onClick={() => setConfirmOpen(true)}
      >
        <Shuffle className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
        {t('autoAssignRedo')}
      </Button>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t('autoAssignRedo')}</AlertDialogTitle>
            <AlertDialogDescription>{t('autoAssignRedoConfirm')}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('autoAssignCancel')}</AlertDialogCancel>
            <Button
              type="button"
              onClick={() => {
                setConfirmOpen(false)
                onRedo()
              }}
            >
              {t('autoAssignRedoAction')}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
