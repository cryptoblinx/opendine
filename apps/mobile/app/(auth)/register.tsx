import { useState } from 'react'
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  SafeAreaView, KeyboardAvoidingView, Platform, Alert, ActivityIndicator, ScrollView,
} from 'react-native'
import { Redirect, router, useLocalSearchParams } from 'expo-router'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { t } from '@/i18n'

export default function RegisterScreen() {
  const { token, hydrated, setAuth } = useAuthStore()
  const { redirect } = useLocalSearchParams<{ redirect?: string }>()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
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

  async function handleRegister() {
    if (!fullName || !email || !password) {
      Alert.alert(t('common.error'), t('auth.fillRequired'))
      return
    }
    if (password.length < 8) {
      Alert.alert(t('common.error'), t('auth.passwordTooShort'))
      return
    }
    try {
      setLoading(true)
      const res = await api.post('/auth/register', {
        full_name: fullName,
        email,
        phone: phone || undefined,
        password,
        role: 'diner',
      })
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
        style={{ flex: 1 }}
      >
        <ScrollView contentContainerStyle={styles.inner} keyboardShouldPersistTaps="handled">
          <View style={styles.header}>
            <TouchableOpacity onPress={() => router.back()} style={styles.backBtn}>
              <Text style={styles.backText}>{t('common.back')}</Text>
            </TouchableOpacity>
            <Text style={styles.title}>{t('auth.registerTitle')}</Text>
            <Text style={styles.subtitle}>{t('auth.registerSubtitle')}</Text>
          </View>

          <View style={styles.form}>
            {[
              { label: t('auth.fullName'), value: fullName, setter: setFullName, placeholder: t('auth.fullNamePlaceholder') },
              { label: t('auth.email') + ' *', value: email, setter: setEmail, placeholder: t('auth.emailPlaceholder'), type: 'email-address' as const },
              { label: t('auth.phone'), value: phone, setter: setPhone, placeholder: '+34 612 345 678', type: 'phone-pad' as const },
            ].map(({ label, value, setter, placeholder, type }) => (
              <View key={label} style={styles.field}>
                <Text style={styles.label}>{label}</Text>
                <TextInput
                  style={styles.input}
                  value={value}
                  onChangeText={setter}
                  keyboardType={type}
                  autoCapitalize={type === 'email-address' ? 'none' : 'words'}
                  placeholder={placeholder}
                  placeholderTextColor="#a8a29e"
                />
              </View>
            ))}
            <View style={styles.field}>
              <Text style={styles.label}>{t('auth.passwordLabel')}</Text>
              <TextInput
                style={styles.input}
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                placeholder={t('auth.passwordPlaceholder')}
                placeholderTextColor="#a8a29e"
              />
            </View>

            <TouchableOpacity
              style={[styles.button, loading && styles.buttonDisabled]}
              onPress={handleRegister}
              disabled={loading}
            >
              {loading ? (
                <ActivityIndicator color="#fff" />
              ) : (
                <Text style={styles.buttonText}>{t('auth.registerButton')}</Text>
              )}
            </TouchableOpacity>

            <TouchableOpacity
              onPress={() =>
                router.push({
                  pathname: '/(auth)/login',
                  params: redirectPath ? { redirect: redirectPath } : {},
                })
              }
              style={styles.link}
            >
              <Text style={styles.linkText}>{t('auth.hasAccount')}</Text>
            </TouchableOpacity>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  centered: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  inner: { paddingHorizontal: 24, paddingBottom: 40 },
  header: { paddingTop: 20, paddingBottom: 24 },
  backBtn: { marginBottom: 16 },
  backText: { color: '#ea580c', fontSize: 16 },
  title: { fontSize: 28, fontWeight: '700', color: '#1c1917' },
  subtitle: { fontSize: 15, color: '#78716c', marginTop: 4 },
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
