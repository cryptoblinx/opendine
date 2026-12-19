import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
import { format, parseISO } from 'date-fns'
import { appLocale, type AppLocale } from '@/i18n/locales'
import { DATE_FNS_LOCALE_MAP } from '@/lib/dateLocales'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(date: string | Date, fmt = 'PPP', locale = 'en'): string {
  const d = typeof date === 'string' ? parseISO(date) : date
  const code = appLocale(locale)
  return format(d, fmt, { locale: DATE_FNS_LOCALE_MAP[code] ?? DATE_FNS_LOCALE_MAP.en })
}

export function formatTime(time: string): string {
  // time can be "HH:MM" or ISO string
  if (time.includes('T')) {
    return format(parseISO(time), 'HH:mm')
  }
  return time
}

export function priceRangeLabel(range: number): string {
  return '€'.repeat(range)
}

export function statusColor(status: string): string {
  const map: Record<string, string> = {
    confirmed: 'bg-green-100 text-green-800',
    pending: 'bg-yellow-100 text-yellow-800',
    cancelled: 'bg-red-100 text-red-800',
    completed: 'bg-blue-100 text-blue-800',
    no_show: 'bg-gray-100 text-gray-800',
    approved: 'bg-green-100 text-green-800',
    rejected: 'bg-red-100 text-red-800',
    suspended: 'bg-orange-100 text-orange-800',
    waiting: 'bg-yellow-100 text-yellow-800',
    notified: 'bg-blue-100 text-blue-800',
  }
  return map[status] ?? 'bg-gray-100 text-gray-800'
}

export function statusLabel(status: string, locale: AppLocale = 'en'): string {
  const labels: Record<string, Record<AppLocale, string>> = {
    confirmed: {
      es: 'Confirmada', en: 'Confirmed', fr: 'Confirmée', it: 'Confermata', de: 'Bestätigt',
      zh: '已确认', ar: 'مؤكدة',
    },
    pending: {
      es: 'Pendiente', en: 'Pending', fr: 'En attente', it: 'In attesa', de: 'Ausstehend',
      zh: '待确认', ar: 'قيد الانتظار',
    },
    cancelled: {
      es: 'Cancelada', en: 'Cancelled', fr: 'Annulée', it: 'Cancellata', de: 'Storniert',
      zh: '已取消', ar: 'ملغاة',
    },
    completed: {
      es: 'Completada', en: 'Completed', fr: 'Terminée', it: 'Completata', de: 'Abgeschlossen',
      zh: '已完成', ar: 'مكتملة',
    },
    no_show: {
      es: 'No presentado', en: 'No-show', fr: 'Absent', it: 'Non presentato', de: 'Nicht erschienen',
      zh: '未到店', ar: 'لم يحضر',
    },
    approved: {
      es: 'Aprobado', en: 'Approved', fr: 'Approuvé', it: 'Approvato', de: 'Genehmigt',
      zh: '已批准', ar: 'موافق عليه',
    },
    rejected: {
      es: 'Rechazado', en: 'Rejected', fr: 'Refusé', it: 'Rifiutato', de: 'Abgelehnt',
      zh: '已拒绝', ar: 'مرفوض',
    },
    suspended: {
      es: 'Suspendido', en: 'Suspended', fr: 'Suspendu', it: 'Sospeso', de: 'Gesperrt',
      zh: '已暂停', ar: 'موقوف',
    },
    pending_approval: {
      es: 'Pendiente aprobación', en: 'Pending approval', fr: "En attente d'approbation", it: 'In attesa di approvazione', de: 'Ausstehende Genehmigung',
      zh: '待审批', ar: 'بانتظار الموافقة',
    },
    waiting: {
      es: 'En espera', en: 'Waiting', fr: 'En attente', it: 'In attesa', de: 'Wartend',
      zh: '等候中', ar: 'في الانتظار',
    },
    notified: {
      es: 'Notificado', en: 'Notified', fr: 'Notifié', it: 'Notificato', de: 'Benachrichtigt',
      zh: '已通知', ar: 'تم الإشعار',
    },
  }
  return labels[status]?.[locale] ?? status
}
