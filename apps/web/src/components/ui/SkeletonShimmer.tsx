import { cn } from '@/lib/utils'

interface SkeletonShimmerProps {
  className?: string
  style?: React.CSSProperties
}

export function SkeletonShimmer({ className, style }: SkeletonShimmerProps) {
  return (
    <span
      className={cn('block rounded-lg', className)}
      style={{
        background:
          'linear-gradient(90deg, var(--line-2) 25%, color-mix(in oklab, var(--line) 60%, var(--bg)) 50%, var(--line-2) 75%)',
        backgroundSize: '200% 100%',
        animation: 'shimmer 1.5s infinite',
        ...style,
      }}
    />
  )
}
