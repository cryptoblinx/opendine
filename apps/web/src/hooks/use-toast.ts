import { useState } from 'react'

type ToastVariant = 'default' | 'destructive'

interface Toast {
  id: string
  title?: string
  description?: string
  variant?: ToastVariant
  action?: React.ReactNode
}

let toastCount = 0

const listeners: Array<(toasts: Toast[]) => void> = []
let memoryToasts: Toast[] = []

function dispatch(toast: Toast) {
  memoryToasts = [...memoryToasts, toast]
  listeners.forEach((l) => l(memoryToasts))
  setTimeout(() => {
    memoryToasts = memoryToasts.filter((t) => t.id !== toast.id)
    listeners.forEach((l) => l(memoryToasts))
  }, 4000)
}

export function toast(props: Omit<Toast, 'id'>) {
  const id = String(++toastCount)
  dispatch({ ...props, id })
}

export function useToast() {
  const [toasts, setToasts] = useState<Toast[]>(memoryToasts)
  useState(() => {
    listeners.push(setToasts)
    return () => {
      const idx = listeners.indexOf(setToasts)
      listeners.splice(idx, 1)
    }
  })
  return { toasts, toast }
}
