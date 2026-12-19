import { View, Text } from 'react-native'
import { t } from '@/i18n'

const STATUS_COLORS: Record<string, string> = {
  confirmed: '#16a34a',
  pending: '#ca8a04',
  cancelled: '#dc2626',
  completed: '#2563eb',
  no_show: '#6b7280',
  waiting: '#9333ea',
  notified: '#0f766e',
  expired: '#6b7280',
}

export function StatusBadge({ status }: { status: string }) {
  const color = STATUS_COLORS[status] ?? '#6b7280'
  return (
    <View style={{ backgroundColor: color + '20', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 20 }}>
      <Text style={{ fontSize: 12, fontWeight: '600', color }}>
        {t(`status.${status}`) ?? status}
      </Text>
    </View>
  )
}
