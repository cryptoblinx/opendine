import { View, Text, StyleSheet, TouchableOpacity, SafeAreaView } from 'react-native'
import { Redirect, router } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { t } from '@/i18n'
import { useAuthStore } from '@/store/auth'

export default function WelcomeScreen() {
  const { token, hydrated } = useAuthStore()

  if (hydrated && token) {
    return <Redirect href="/(tabs)/discover" />
  }

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar style="dark" />
      <View style={styles.content}>
        <View style={styles.logoContainer}>
          <Text style={styles.logoIcon}>🍽️</Text>
          <Text style={styles.logoText}>OpenDine</Text>
          <Text style={styles.tagline}>{t('welcome.tagline')}</Text>
        </View>

        <View style={styles.actions}>
          <TouchableOpacity style={styles.primaryButton} onPress={() => router.push('/(auth)/register')}>
            <Text style={styles.primaryButtonText}>{t('welcome.createAccount')}</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.secondaryButton} onPress={() => router.push('/(auth)/login')}>
            <Text style={styles.secondaryButtonText}>{t('welcome.login')}</Text>
          </TouchableOpacity>
        </View>

      </View>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff7ed' },
  content: {
    flex: 1,
    paddingHorizontal: 32,
    justifyContent: 'space-between',
    paddingVertical: 60,
  },
  logoContainer: { alignItems: 'center', gap: 12 },
  logoIcon: { fontSize: 64 },
  logoText: { fontSize: 40, fontWeight: '700', color: '#1c1917', letterSpacing: -1 },
  tagline: {
    fontSize: 16,
    color: '#78716c',
    textAlign: 'center',
    lineHeight: 24,
    marginTop: 8,
  },
  actions: { gap: 12 },
  primaryButton: {
    backgroundColor: '#ea580c',
    borderRadius: 12,
    paddingVertical: 16,
    alignItems: 'center',
  },
  primaryButtonText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  secondaryButton: {
    backgroundColor: '#fff',
    borderRadius: 12,
    paddingVertical: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#e7e5e4',
  },
  secondaryButtonText: { color: '#1c1917', fontSize: 16, fontWeight: '600' },
})
