import { View, Text } from 'react-native'

export function StarRow({ rating, size = 14 }: { rating: number; size?: number }) {
  return (
    <View style={{ flexDirection: 'row', gap: 2 }}>
      {[1, 2, 3, 4, 5].map((i) => (
        <Text key={i} style={{ fontSize: size, color: i <= rating ? '#f59e0b' : '#e7e5e4' }}>★</Text>
      ))}
    </View>
  )
}
