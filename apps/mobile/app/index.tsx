import { Redirect } from 'expo-router'
import { ActivityIndicator, View } from 'react-native'
import { useAuthStore } from '@/store/auth'

export default function Index() {
  const { token, hydrated } = useAuthStore()

  if (!hydrated) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#fafaf9' }}>
        <ActivityIndicator color="#ea580c" />
      </View>
    )
  }

  return <Redirect href={token ? '/(tabs)/discover' : '/(auth)/welcome'} />
}
