import { useState, useCallback } from 'react'
import {
  View, Text, StyleSheet, TouchableOpacity, SafeAreaView,
  TextInput, ScrollView, ActivityIndicator, Alert, KeyboardAvoidingView, Platform,
} from 'react-native'
import { useLocalSearchParams, router } from 'expo-router'
import { useMutation, useQueryClient, useQuery } from '@tanstack/react-query'
import { api, getErrorMessage } from '@/lib/api'
import type { PublicRestaurant } from '@opendine/types'
import { format, parseISO } from 'date-fns'
import { dateLocale, t } from '@/i18n'
import { useAuthStore } from '@/store/auth'

export default function BookingScreen() {
  const { restaurantId, date, time, party_size, zone } = useLocalSearchParams<{
    restaurantId: string
    date: string
    time: string
    party_size: string
    zone?: string
  }>()
  const { token, hydrated } = useAuthStore()
  const qc = useQueryClient()

  const [notes, setNotes] = useState('')
  const [specialRequests, setSpecialRequests] = useState('')
  const hasRequiredParams = !!restaurantId && !!date && !!time && !!party_size

  const { data: restaurant } = useQuery<PublicRestaurant>({
    queryKey: ['restaurant', restaurantId],
    queryFn: () => api.get(`/restaurants/${restaurantId}`).then((r) => r.data),
  })

  const showSuccess = useCallback(() => {
    qc.invalidateQueries({ queryKey: ['my-reservations'] })
    Alert.alert(
      t('booking.successTitle'),
      t('booking.successBody', {
        restaurant: restaurant?.name ?? '',
        date: date ? format(parseISO(date), 'PPP', { locale: dateLocale() }) : '',
        time,
      }),
      [{ text: t('booking.viewReservations'), onPress: () => router.replace('/(tabs)/reservations') }]
    )
  }, [qc, restaurant, date, time])

  const bookMutation = useMutation({
    mutationFn: () =>
      api.post('/reservations', {
        restaurant_id: restaurantId,
        party_size: Number(party_size),
        reservation_date: date,
        reservation_start: time,
        notes: notes || undefined,
        special_requests: specialRequests || undefined,
        ...(zone ? { zone } : {}),
      }),
    onSuccess: () => showSuccess(),
    onError: (e) => Alert.alert(t('booking.errorTitle'), getErrorMessage(e)),
  })

  const dateFormatted = date
    ? format(parseISO(date), 'PPPP', { locale: dateLocale() })
    : ''

  if (!hydrated) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.content}>
          <ActivityIndicator color="#ea580c" />
        </View>
      </SafeAreaView>
    )
  }

  if (!token) {
    const redirectPath = hasRequiredParams
      ? `/booking/${restaurantId}?date=${date}&time=${time}&party_size=${party_size}${zone ? `&zone=${zone}` : ''}`
      : '/(tabs)/discover'
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.content}>
          <Text style={styles.title}>{t('auth.loginRequired')}</Text>
          <Text style={styles.errorText}>{t('booking.loginRequiredBody')}</Text>
          <TouchableOpacity
            style={styles.confirmBtn}
            onPress={() =>
              router.replace({
                pathname: '/(auth)/login',
                params: { redirect: redirectPath },
              })
            }
          >
            <Text style={styles.confirmBtnText}>{t('auth.loginTitle')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  if (!hasRequiredParams) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.content}>
          <Text style={styles.title}>{t('booking.invalidPayloadTitle')}</Text>
          <Text style={styles.errorText}>{t('booking.invalidPayloadBody')}</Text>
          <TouchableOpacity onPress={() => router.back()} style={styles.cancelBtn}>
            <Text style={styles.cancelBtnText}>{t('booking.back')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <Text style={styles.title}>{t('booking.title')}</Text>

        {/* Summary */}
        <View style={styles.summaryCard}>
          <Text style={styles.restaurantName}>{restaurant?.name ?? '…'}</Text>
          <View style={styles.summaryRows}>
            <View style={styles.summaryRow}>
              <Text style={styles.summaryIcon}>📅</Text>
              <Text style={[styles.summaryText, { textTransform: 'capitalize' }]}>{dateFormatted}</Text>
            </View>
            <View style={styles.summaryRow}>
              <Text style={styles.summaryIcon}>🕐</Text>
              <Text style={styles.summaryText}>{time}</Text>
            </View>
            <View style={styles.summaryRow}>
              <Text style={styles.summaryIcon}>👥</Text>
              <Text style={styles.summaryText}>{t('booking.guests', { count: Number(party_size) })}</Text>
            </View>
          </View>
        </View>

        {/* Notes */}
        <View style={styles.field}>
          <Text style={styles.label}>{t('booking.notes')}</Text>
          <TextInput
            style={styles.textarea}
            value={notes}
            onChangeText={setNotes}
            placeholder={t('booking.notesPlaceholder')}
            placeholderTextColor="#a8a29e"
            multiline
            numberOfLines={3}
          />
        </View>
        <View style={styles.field}>
          <Text style={styles.label}>{t('booking.specialRequests')}</Text>
          <TextInput
            style={styles.textarea}
            value={specialRequests}
            onChangeText={setSpecialRequests}
            placeholder={t('booking.specialRequestsPlaceholder')}
            placeholderTextColor="#a8a29e"
            multiline
            numberOfLines={3}
          />
        </View>

        {/* Policy */}
        {restaurant?.cancellation_policy && (
          <View style={styles.policyBox}>
            <Text style={styles.policyTitle}>{t('booking.cancellationPolicy')}</Text>
            <Text style={styles.policyText}>{restaurant.cancellation_policy}</Text>
          </View>
        )}

        <TouchableOpacity
          style={[styles.confirmBtn, bookMutation.isPending && styles.confirmBtnDisabled]}
          onPress={() => bookMutation.mutate()}
          disabled={bookMutation.isPending}
        >
          {bookMutation.isPending ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.confirmBtnText}>{t('booking.confirm')}</Text>
          )}
        </TouchableOpacity>

        <TouchableOpacity onPress={() => router.back()} style={styles.cancelBtn}>
          <Text style={styles.cancelBtnText}>{t('booking.back')}</Text>
        </TouchableOpacity>
      </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  content: { padding: 24, gap: 20, paddingBottom: 60 },
  title: { fontSize: 24, fontWeight: '700', color: '#1c1917' },
  errorText: { color: '#78716c', lineHeight: 20 },
  summaryCard: {
    backgroundColor: '#fff7ed',
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: '#fed7aa',
  },
  restaurantName: { fontSize: 18, fontWeight: '600', color: '#1c1917', marginBottom: 14 },
  summaryRows: { gap: 10 },
  summaryRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  summaryIcon: { fontSize: 16 },
  summaryText: { fontSize: 15, color: '#44403c' },
  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: '500', color: '#44403c' },
  textarea: {
    borderWidth: 1,
    borderColor: '#e7e5e4',
    borderRadius: 10,
    padding: 12,
    fontSize: 14,
    color: '#1c1917',
    backgroundColor: '#fafaf9',
    textAlignVertical: 'top',
    minHeight: 80,
  },
  policyBox: {
    backgroundColor: '#fafaf9',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: '#f5f5f4',
  },
  policyTitle: { fontSize: 13, fontWeight: '600', color: '#44403c', marginBottom: 4 },
  policyText: { fontSize: 13, color: '#78716c', lineHeight: 18 },
  confirmBtn: {
    backgroundColor: '#ea580c',
    borderRadius: 14,
    paddingVertical: 16,
    alignItems: 'center',
  },
  confirmBtnDisabled: { opacity: 0.6 },
  confirmBtnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  cancelBtn: { alignItems: 'center', paddingVertical: 8 },
  cancelBtnText: { color: '#78716c', fontSize: 15 },
})
