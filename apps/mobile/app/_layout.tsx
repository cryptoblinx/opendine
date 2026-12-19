import { useEffect } from 'react'
import { Platform } from 'react-native'
import { Stack } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import * as SplashScreen from 'expo-splash-screen'
import * as Notifications from 'expo-notifications'
import Constants from 'expo-constants'
import { SafeAreaProvider } from 'react-native-safe-area-context'
import { rehydrateAuth, useAuthStore } from '@/store/auth'
import { api } from '@/lib/api'
import { t } from '@/i18n'

// Push notifications need an EAS project id. They stay off until one is set
// (EXPO_PUBLIC_EAS_PROJECT_ID, or extra.eas.projectId in app.json).
const EAS_PROJECT_ID =
  process.env.EXPO_PUBLIC_EAS_PROJECT_ID ||
  Constants.expoConfig?.extra?.eas?.projectId ||
  Constants.easConfig?.projectId ||
  null

SplashScreen.preventAutoHideAsync()

// Configure notification handler for foreground display
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
})

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60 * 1000, retry: 1 } },
})

// ─── Push token registration ──────────────────────────────────────────────────

async function registerForPushNotifications(): Promise<string | null> {
  if (Platform.OS === 'web' || !EAS_PROJECT_ID) return null

  const { status: existing } = await Notifications.getPermissionsAsync()
  let finalStatus = existing
  if (existing !== 'granted') {
    const { status } = await Notifications.requestPermissionsAsync()
    finalStatus = status
  }
  if (finalStatus !== 'granted') return null

  try {
    const token = (await Notifications.getExpoPushTokenAsync({ projectId: EAS_PROJECT_ID })).data
    return token
  } catch {
    return null
  }
}

async function syncPushToken() {
  const token = await registerForPushNotifications()
  if (token) {
    try {
      await api.patch('/auth/me', { expo_push_token: token })
    } catch {
      // Non-critical: the app works without push, so a failed sync is ignored
    }
  }
}

// ─── Root Layout ──────────────────────────────────────────────────────────────

export default function RootLayout() {
  useEffect(() => {
    let active = true

    if (Platform.OS === 'android') {
      Notifications.setNotificationChannelAsync('reservations', {
        name: t('notifications.channelName'),
        importance: Notifications.AndroidImportance.MAX,
        vibrationPattern: [0, 250, 250, 250],
        lightColor: '#ea580c',
      })
    }

    // Rehydrate persisted auth, then register push token if logged in.
    ;(async () => {
      await rehydrateAuth()
      if (!active) return
      const { user } = useAuthStore.getState()
      if (user?.id) {
        await syncPushToken()
      }
      await SplashScreen.hideAsync()
    })()

    return () => {
      active = false
    }
  }, [])

  // Register when user logs in within the session
  useEffect(() => {
    return useAuthStore.subscribe((state, prev) => {
      if (state.user?.id && !prev.user?.id) {
        syncPushToken()
      }
    })
  }, [])

  return (
    <SafeAreaProvider>
    <QueryClientProvider client={queryClient}>
      <Stack screenOptions={{ headerShown: false }}>
        <Stack.Screen name="(auth)" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="restaurant/[id]" options={{ headerShown: true, title: '' }} />
        <Stack.Screen name="booking/[restaurantId]" options={{ headerShown: true, title: t('screens.newBooking') }} />
        <Stack.Screen name="reservation/[id]" options={{ headerShown: true, title: t('screens.reservation') }} />
        <Stack.Screen name="profile-edit" options={{ headerShown: true, title: t('screens.editProfile') }} />
      </Stack>
      <StatusBar style="auto" />
    </QueryClientProvider>
    </SafeAreaProvider>
  )
}
