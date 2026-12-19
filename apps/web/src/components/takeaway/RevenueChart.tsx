'use client'

import { useTranslations } from 'next-intl'
import { useMoneyFormatter, useTakeawayCurrency } from '@/hooks/useMoney'

interface DailyRevenue {
  date: string
  revenue: string
  orders: number
}

interface RevenueChartProps {
  data: DailyRevenue[]
  height?: number
}

export function RevenueChart({ data, height = 120 }: RevenueChartProps) {
  const t = useTranslations('takeawayStats')
  const money = useMoneyFormatter(useTakeawayCurrency())
  if (!data.length) return null

  const values = data.map(d => parseFloat(d.revenue))
  const maxVal = Math.max(...values, 1)

  const barWidth = 28
  const gap = 8
  const paddingX = 16
  const paddingY = 8
  const labelHeight = 20
  const totalWidth = data.length * (barWidth + gap) - gap + paddingX * 2
  const chartHeight = height - labelHeight - paddingY

  return (
    <svg
      viewBox={`0 0 ${totalWidth} ${height}`}
      width="100%"
      style={{ display: 'block', overflow: 'visible' }}
      aria-label={t('revenueChart')}
    >
      {data.map((d, i) => {
        const val = parseFloat(d.revenue)
        const barH = Math.max((val / maxVal) * chartHeight, val > 0 ? 4 : 0)
        const x = paddingX + i * (barWidth + gap)
        const y = paddingY + chartHeight - barH
        const label = new Date(d.date).toLocaleDateString(undefined, { weekday: 'short' }).slice(0, 3)

        return (
          <g key={d.date}>
            <rect
              x={x}
              y={y}
              width={barWidth}
              height={barH}
              rx={6}
              fill="#f97316"
              opacity={val > 0 ? 1 : 0.15}
            >
              <title>{money(val)} · {t('topDishCount', { count: d.orders })}</title>
            </rect>
            <text
              x={x + barWidth / 2}
              y={height - 4}
              textAnchor="middle"
              fontSize="10"
              fill="#a8a29e"
              fontFamily="system-ui, sans-serif"
            >
              {label}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
