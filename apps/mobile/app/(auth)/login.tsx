import { useState } from 'react'
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  SafeAreaView, KeyboardAvoidingView, Platform, Alert, ActivityIndicator,
} from 'react-native'
import { Redirect, router, useLocalSearchParams } from 'expo-router'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { t } from '@/i18n'

export default function LoginScreen() {
  const { token, hydrated, setAuth } = useAuthStore()
  const { redirect } = useLocalSearchParams<{ redirect?: string }>()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)

  if (!hydrated) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <ActivityIndicator color="#ea580c" />
        </View>
      </SafeAreaView>
    )
  }

  if (hydrated && token) {
    return <Redirect href="/(tabs)/discover" />
  }

  const redirectPath = typeof redirect === 'string' && redirect.startsWith('/') ? redirect : null

  async function handleLogin() {
    if (!email || !password) {
      Alert.alert(t('common.error'), t('auth.fillFields'))
      return
    }
    try {
      setLoading(true)
      const res = await api.post('/auth/login', { email, password })
      await setAuth(res.data.user, res.data.access_token)
      router.replace((redirectPath ?? '/(tabs)/discover') as never)
    } catch (e) {
      Alert.alert(t('common.error'), getErrorMessage(e))
    } finally {
      setLoading(false)
    }
  }

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        style={styles.inner}
      >
        <View style={styles.header}>
          <TouchableOpacity onPress={() => router.back()} style={styles.backBtn}>
            <Text style={styles.backText}>{t('common.back')}</Text>
          </TouchableOpacity>
          <Text style={styles.title}>{t('auth.loginTitle')}</Text>
        </View>

        <View style={styles.form}>
          <View style={styles.field}>
            <Text style={styles.label}>{t('auth.email')}</Text>
            <TextInput
              style={styles.input}
              value={email}
              onChangeText={setEmail}
              keyboardType="email-address"
              autoCapitalize="none"
              autoComplete="email"
              placeholder={t('auth.emailPlaceholder')}
              placeholderTextColor="#a8a29e"
            />
          </View>
          <View style={styles.field}>
            <Text style={styles.label}>{t('auth.password')}</Text>
            <TextInput
              style={styles.input}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
              placeholder="••••••••"
              placeholderTextColor="#a8a29e"
            />
          </View>

          <TouchableOpacity
            style={[styles.button, loading && styles.buttonDisabled]}
            onPress={handleLogin}
            disabled={loading}
          >
            {loading ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.buttonText}>{t('auth.loginButton')}</Text>
            )}
          </TouchableOpacity>

          <TouchableOpacity
            onPress={() =>
              router.push({
                pathname: '/(auth)/register',
                params: redirectPath ? { redirect: redirectPath } : {},
              })
            }
            style={styles.link}
          >
            <Text style={styles.linkText}>{t('auth.noAccount')}</Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  centered: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  inner: { flex: 1, paddingHorizontal: 24 },
  header: { paddingTop: 20, paddingBottom: 32 },
  backBtn: { marginBottom: 16 },
  backText: { color: '#ea580c', fontSize: 16 },
  title: { fontSize: 28, fontWeight: '700', color: '#1c1917' },
  form: { gap: 16 },
  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: '500', color: '#44403c' },
  input: {
    borderWidth: 1,
    borderColor: '#e7e5e4',
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 15,
    color: '#1c1917',
    backgroundColor: '#fafaf9',
  },
  button: {
    backgroundColor: '#ea580c',
    borderRadius: 12,
    paddingVertical: 16,
    alignItems: 'center',
    marginTop: 8,
  },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  link: { alignItems: 'center', marginTop: 8 },
  linkText: { color: '#ea580c', fontSize: 14 },
})
