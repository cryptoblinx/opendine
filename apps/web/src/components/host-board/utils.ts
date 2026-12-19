import type { HostBoardSlot, TableBoardState } from './types'

export function toMinutes(value: string): number {
  const [h, m] = value.split(':').map(Number)
  return h * 60 + m
}

export function slotStateClass(state: HostBoardSlot['state']): string {
  if (state === 'available') return 'bg-emerald-50 border-emerald-200 text-emerald-700'
  if (state === 'limited') return 'bg-amber-50 border-amber-200 text-amber-700'
  if (state === 'full') return 'bg-rose-50 border-rose-200 text-rose-700'
  return 'bg-stone-100 border-stone-200 text-stone-500'
}

export function tableStateClass(state: TableBoardState): string {
  if (state === 'free') return 'bg-emerald-100 text-emerald-800'
  if (state === 'reserved') return 'bg-blue-100 text-blue-800'
  if (state === 'session_open') return 'bg-amber-100 text-amber-800'
  if (state === 'session_blocked') return 'bg-rose-100 text-rose-800'
  return 'bg-stone-100 text-stone-700'
}

export function reservationStatusClass(status: string): string {
  if (status === 'confirmed') return 'bg-blue-100 text-blue-800 border-blue-200'
  if (status === 'pending') return 'bg-amber-100 text-amber-800 border-amber-200'
  if (status === 'completed') return 'bg-emerald-100 text-emerald-800 border-emerald-200'
  if (status === 'no_show') return 'bg-stone-200 text-stone-700 border-stone-300'
  if (status === 'cancelled') return 'bg-rose-100 text-rose-800 border-rose-200'
  return 'bg-stone-100 text-stone-700 border-stone-200'
}
