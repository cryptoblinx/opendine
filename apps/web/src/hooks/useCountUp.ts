'use client'

import { useState, useEffect } from 'react'

export function useCountUp(target: number, duration = 1200, run = true): number {
  const [value, setValue] = useState(0)

  useEffect(() => {
    if (!run) return
    let raf: number
    let t0: number | null = null

    const step = (timestamp: number) => {
      if (t0 === null) t0 = timestamp
      const progress = Math.min((timestamp - t0) / duration, 1)
      // Cubic ease-out
      const eased = 1 - Math.pow(1 - progress, 3)
      setValue(Math.round(eased * target))
      if (progress < 1) {
        raf = requestAnimationFrame(step)
      } else {
        setValue(target)
      }
    }

    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [target, duration, run])

  return value
}
