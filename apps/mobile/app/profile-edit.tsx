import { useEffect, useState } from 'react'
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  SafeAreaView, ScrollView, Alert, ActivityIndicator, KeyboardAvoidingView, Platform,
} from 'react-native'
import { router } from 'expo-router'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { t } from '@/i18n'
import type { User } from '@opendine/types'

export default function ProfileEditScreen() {
  const { user, setAuth } = useAuthStore()
  const qc = useQueryClient()

  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [phone, setPhone] = useState(user?.phone ?? '')
  const [language, setLanguage] = useState<'es' | 'en'>(
    (user?.preferred_language as 'es' | 'en') ?? 'en'
  )

  useEffect(() => {
    if (user) {
      setFullName(user.full_name)
      setPhone(user.phone ?? '')
      setLanguage((user.preferred_language as 'es' | 'en') ?? 'en')
    }
  }, [user])

  // The phone goes out only when the diner changed it. Resending the stored one
  // fails on a legacy number the API can no longer parse, and a stale store
  // would overwrite (and un-verify) a phone verified on the web.
  const typedPhone = phone.trim()
  const phoneChanged = typedPhone !== '' && typedPhone !== (user?.phone ?? '').trim()

  const updateMutation = useMutation({
    mutationFn: () =>
      api.patch<User>('/auth/me', {
        full_name: fullName.trim() || undefined,
        phone: phoneChanged ? typedPhone : undefined,
        preferred_language: language,
      }),
    onSuccess: async (res) => {
      const currentToken = useAuthStore.getState().token
      if (currentToken) {
        await setAuth(res.data, currentToken)
      }
      qc.invalidateQueries({ queryKey: ['my-reservations'] })
      Alert.alert(t('profileEdit.successTitle'), t('profileEdit.successBody'))
      router.back()
    },
    onError: (error) => Alert.alert(t('common.error'), getErrorMessage(error)),
  })

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <View style={styles.field}>
            <Text style={styles.label}>{t('profileEdit.fullName')}</Text>
            <TextInput
              style={styles.input}
              value={fullName}
              onChangeText={setFullName}
              autoCapitalize="words"
              autoComplete="name"
              placeholder="Tu nombre completo"
              placeholderTextColor="#a8a29e"
            />
          </View>

          <View style={styles.field}>
            <Text style={styles.label}>{t('profileEdit.phone')}</Text>
            <TextInput
              style={styles.input}
              value={phone}
              onChangeText={setPhone}
              keyboardType="phone-pad"
              autoComplete="tel"
              placeholder="+34 612 345 678"
              placeholderTextColor="#a8a29e"
            />
          </View>

          <View style={styles.field}>
            <Text style={styles.label}>{t('profileEdit.language')}</Text>
            <View style={styles.langRow}>
              <TouchableOpacity
                style={[styles.langBtn, language === 'es' && styles.langBtnActive]}
                onPress={() => setLanguage('es')}
              >
                <Text style={[styles.langBtnText, language === 'es' && styles.langBtnTextActive]}>
                  {t('profileEdit.langEs')}
                </Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.langBtn, language === 'en' && styles.langBtnActive]}
                onPress={() => setLanguage('en')}
              >
                <Text style={[styles.langBtnText, language === 'en' && styles.langBtnTextActive]}>
                  {t('profileEdit.langEn')}
                </Text>
              </TouchableOpacity>
            </View>
          </View>

          <TouchableOpacity
            style={[styles.saveBtn, updateMutation.isPending && styles.disabledBtn]}
            onPress={() => updateMutation.mutate()}
            disabled={updateMutation.isPending}
          >
            {updateMutation.isPending ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.saveBtnText}>{t('profileEdit.save')}</Text>
            )}
          </TouchableOpacity>

          <TouchableOpacity style={styles.cancelBtn} onPress={() => router.back()}>
            <Text style={styles.cancelBtnText}>{t('common.cancel')}</Text>
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  content: { padding: 24, gap: 20, paddingBottom: 48 },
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
  langRow: { flexDirection: 'row', gap: 10 },
  langBtn: {
    flex: 1,
    minHeight: 44,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#e7e5e4',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#fafaf9',
  },
  langBtnActive: { backgroundColor: '#ea580c', borderColor: '#ea580c' },
  langBtnText: { fontSize: 14, fontWeight: '600', color: '#44403c' },
  langBtnTextActive: { color: '#fff' },
  saveBtn: {
    backgroundColor: '#ea580c',
    borderRadius: 14,
    paddingVertical: 15,
    alignItems: 'center',
    marginTop: 8,
    minHeight: 46,
    justifyContent: 'center',
  },
  disabledBtn: { opacity: 0.6 },
  saveBtnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  cancelBtn: { alignItems: 'center', paddingVertical: 10, minHeight: 44, justifyContent: 'center' },
  cancelBtnText: { color: '#78716c', fontSize: 15 },
})
