import { Alert, SafeAreaView, StyleSheet, Text, TouchableOpacity, View } from 'react-native'
import { router } from 'expo-router'
import { useAuthStore } from '@/store/auth'
import { t } from '@/i18n'

export default function ProfileScreen() {
  const { user, clearAuth } = useAuthStore()

  function handleLogout() {
    Alert.alert(t('profile.logoutTitle'), t('profile.logoutConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('profile.logoutAction'),
        style: 'destructive',
        onPress: async () => {
          await clearAuth()
          router.replace('/(auth)/welcome')
        },
      },
    ])
  }

  if (!user) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <Text style={styles.title}>{t('profile.title')}</Text>
          <Text style={styles.subtitle}>{t('profile.loginPrompt')}</Text>
          <TouchableOpacity style={styles.loginBtn} onPress={() => router.push('/(auth)/login')}>
            <Text style={styles.loginBtnText}>{t('auth.loginTitle')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.inner}>
        <View style={styles.header}>
          <Text style={styles.title}>{t('profile.title')}</Text>
        </View>

        <View style={styles.avatar}>
          <Text style={styles.avatarText}>{user.full_name.charAt(0).toUpperCase()}</Text>
        </View>
        <Text style={styles.name}>{user.full_name}</Text>
        <Text style={styles.email}>{user.email}</Text>

        <View style={styles.section}>
          <TouchableOpacity style={styles.menuItem} onPress={() => router.push('/(tabs)/reservations')}>
            <Text style={styles.menuItemText}>{t('profile.menuReservations')}</Text>
            <Text style={styles.arrow}>›</Text>
          </TouchableOpacity>
          <View style={{ height: 1, backgroundColor: '#f5f5f4', marginHorizontal: 16 }} />
          <TouchableOpacity style={styles.menuItem} onPress={() => router.push('/profile-edit')}>
            <Text style={styles.menuItemText}>{t('profile.menuEdit')}</Text>
            <Text style={styles.arrow}>›</Text>
          </TouchableOpacity>
        </View>

        <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
          <Text style={styles.logoutBtnText}>{t('profile.logoutAction')}</Text>
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fafaf9' },
  inner: { flex: 1, paddingHorizontal: 20 },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 40, gap: 12 },
  header: { paddingTop: 16, paddingBottom: 24 },
  title: { fontSize: 26, fontWeight: '700', color: '#1c1917' },
  subtitle: { fontSize: 14, color: '#78716c', textAlign: 'center' },
  avatar: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: '#ea580c',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 12,
  },
  avatarText: { fontSize: 28, fontWeight: '700', color: '#fff' },
  name: { fontSize: 20, fontWeight: '600', color: '#1c1917', marginBottom: 4 },
  email: { fontSize: 14, color: '#78716c', marginBottom: 32 },
  section: {
    backgroundColor: '#fff',
    borderRadius: 16,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#f5f5f4',
    marginBottom: 24,
  },
  menuItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 16,
  },
  menuItemText: { fontSize: 15, color: '#1c1917' },
  arrow: { fontSize: 20, color: '#a8a29e' },
  logoutBtn: {
    borderWidth: 1,
    borderColor: '#fca5a5',
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: 'center',
  },
  logoutBtnText: { color: '#dc2626', fontWeight: '600', fontSize: 15 },
  loginBtn: {
    backgroundColor: '#ea580c',
    borderRadius: 12,
    paddingHorizontal: 24,
    paddingVertical: 12,
    marginTop: 8,
    minHeight: 44,
    justifyContent: 'center',
  },
  loginBtnText: { color: '#fff', fontWeight: '600' },
})
