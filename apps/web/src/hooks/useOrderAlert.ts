'use client'

import { useEffect, useRef } from 'react'
import { APP_NAME } from '@/lib/siteUrl'

function playDing() {
  try {
    const ctx = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.frequency.setValueAtTime(880, ctx.currentTime)
    osc.frequency.exponentialRampToValueAtTime(660, ctx.currentTime + 0.15)
    gain.gain.setValueAtTime(0.4, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4)
    osc.start(ctx.currentTime)
    osc.stop(ctx.currentTime + 0.4)
  } catch {
    // AudioContext not available — silently ignore
  }
}

function showNotification(count: number) {
  if (typeof window === 'undefined') return
  if (Notification.permission !== 'granted') return
  new Notification(APP_NAME, {
    body: count === 1 ? 'New order! Check the kitchen.' : `${count} new orders waiting.`,
    icon: '/icon.svg',
    tag: 'new-order',
  })
}

export function useOrderAlert(activeCount: number) {
  const prevCount = useRef<number | null>(null)

  useEffect(() => {
    if (prevCount.current === null) {
      prevCount.current = activeCount
      return
    }
    if (activeCount > prevCount.current) {
      playDing()
      showNotification(activeCount)
    }
    prevCount.current = activeCount
  }, [activeCount])
}

export function requestNotificationPermission() {
  if (typeof window === 'undefined') return
  if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission()
  }
}
