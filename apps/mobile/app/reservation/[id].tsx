import { useEffect, useState } from 'react'
import {
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Platform,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native'
import { useLocalSearchParams, router } from 'expo-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { format, parseISO } from 'date-fns'
import type { Reservation } from '@opendine/types'
import { api, getErrorMessage } from '@/lib/api'
import { StatusBadge } from '@/components/StatusBadge'
import { dateLocale, t } from '@/i18n'
import { useAuthStore } from '@/store/auth'

export default function ReservationDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { token, hydrated } = useAuthStore()
  const qc = useQueryClient()
  const [notes, setNotes] = useState('')
  const [specialRequests, setSpecialRequests] = useState('')

  const {
    data: reservation,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<Reservation>({
    queryKey: ['reservation-detail', id],
    queryFn: () => api.get(`/reservations/${id}`).then((r) => r.data),
    enabled: !!id && !!token,
  })

  useEffect(() => {
    if (reservation) {
      setNotes(reservation.notes ?? '')
      setSpecialRequests(reservation.special_requests ?? '')
    }
  }, [reservation])

  const updateMutation = useMutation({
    mutationFn: () =>
      api.patch(`/reservations/${id}`, {
        notes: notes.trim() || null,
        special_requests: specialRequests.trim() || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reservation-detail', id] })
      qc.invalidateQueries({ queryKey: ['my-reservations'] })
      Alert.alert(t('reservationDetail.updateSuccessTitle'), t('reservationDetail.updateSuccessBody'))
    },
    onError: (mutationError) => Alert.alert(t('common.error'), getErrorMessage(mutationError)),
  })

  const cancelMutation = useMutation({
    mutationFn: () => api.patch(`/reservations/${id}`, { status: 'cancelled' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reservation-detail', id] })
      qc.invalidateQueries({ queryKey: ['my-reservations'] })
      Alert.alert(t('reservationDetail.cancelSuccessTitle'), t('reservationDetail.cancelSuccessBody'), [
        { text: t('common.ok'), onPress: () => router.replace('/(tabs)/reservations') },
      ])
    },
    onError: (mutationError) => Alert.alert(t('common.error'), getErrorMessage(mutationError)),
  })

  function onCancelPress() {
    Alert.alert(t('reservations.cancelTitle'), t('reservations.cancelConfirm'), [
      { text: t('common.no'), style: 'cancel' },
      {
        text: t('reservations.cancelYes'),
        style: 'destructive',
        onPress: () => cancelMutation.mutate(),
      },
    ])
  }

  if (!hydrated) {
    return (
      <SafeAreaView style={styles.container}>
        <ActivityIndicator style={{ marginTop: 80 }} color="#ea580c" />
      </SafeAreaView>
    )
  }

  if (!token) {
    const redirectPath = id ? `/reservation/${id}` : '/(tabs)/reservations'
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <Text style={styles.errorTitle}>{t('auth.loginRequired')}</Text>
          <Text style={styles.errorText}>{t('reservationDetail.loginRequiredBody')}</Text>
          <TouchableOpacity
            style={styles.retryButton}
            onPress={() =>
              router.replace({
                pathname: '/(auth)/login',
                params: { redirect: redirectPath },
              })
            }
          >
            <Text style={styles.retryButtonText}>{t('auth.loginTitle')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  if (isLoading) {
    return (
      <SafeAreaView style={styles.container}>
        <ActivityIndicator style={{ marginTop: 80 }} color="#ea580c" />
      </SafeAreaView>
    )
  }

  if (isError || !reservation) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <Text style={styles.errorTitle}>{t('reservationDetail.notFound')}</Text>
          <Text style={styles.errorText}>{getErrorMessage(error)}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={() => refetch()}>
            <Text style={styles.retryButtonText}>{t('common.retry')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  const dateText =
    typeof reservation.reservation_date === 'string'
      ? format(parseISO(reservation.reservation_date), 'PPPP', { locale: dateLocale() })
      : String(reservation.reservation_date)
  const canEdit = reservation.status === 'confirmed' || reservation.status === 'pending'
  const canCancel = reservation.status === 'confirmed'
  const restaurantName = (reservation.restaurant as { name?: string } | undefined)?.name ?? 'Restaurante'

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={styles.content}>
          <Text style={styles.title}>{restaurantName}</Text>

          <View style={styles.statusRow}>
            <StatusBadge status={reservation.status} />
          </View>

          <View style={styles.card}>
            <Text style={styles.cardLine}>📅 {dateText}</Text>
            <Text style={styles.cardLine}>🕐 {String(reservation.reservation_start).slice(0, 5)}</Text>
            <Text style={styles.cardLine}>👥 {t('reservations.guests', { count: reservation.party_size })}</Text>
            {(reservation.table as { name?: string } | undefined)?.name ? (
              <Text style={styles.cardLine}>🪑 {t('reservations.table', { name: (reservation.table as { name: string }).name })}</Text>
            ) : null}
          </View>

          <View style={styles.field}>
            <Text style={styles.label}>{t('reservationDetail.notesLabel')}</Text>
            <TextInput
              style={[styles.input, !canEdit && styles.inputDisabled]}
              value={notes}
              onChangeText={setNotes}
              editable={canEdit}
              multiline
              numberOfLines={3}
              placeholder={t('reservationDetail.notesPlaceholder')}
              placeholderTextColor="#a8a29e"
            />
          </View>

          <View style={styles.field}>
            <Text style={styles.label}>{t('reservationDetail.specialRequestsLabel')}</Text>
            <TextInput
              style={[styles.input, !canEdit && styles.inputDisabled]}
              value={specialRequests}
              onChangeText={setSpecialRequests}
              editable={canEdit}
              multiline
              numberOfLines={3}
              placeholder={t('reservationDetail.specialRequestsPlaceholder')}
              placeholderTextColor="#a8a29e"
            />
          </View>

          {canEdit ? (
            <TouchableOpacity
              style={[styles.primaryButton, updateMutation.isPending && styles.disabledButton]}
              onPress={() => updateMutation.mutate()}
              disabled={updateMutation.isPending}
            >
              {updateMutation.isPending ? (
                <ActivityIndicator color="#fff" />
              ) : (
                <Text style={styles.primaryButtonText}>{t('reservationDetail.saveChanges')}</Text>
              )}
            </TouchableOpacity>
          ) : null}

          {canCancel ? (
            <TouchableOpacity
              style={[styles.secondaryButton, cancelMutation.isPending && styles.disabledButton]}
              onPress={onCancelPress}
              disabled={cancelMutation.isPending}
            >
              <Text style={styles.secondaryButtonText}>{t('reservations.cancelTitle')}</Text>
            </TouchableOpacity>
          ) : null}

          <TouchableOpacity style={styles.ghostButton} onPress={() => router.back()}>
            <Text style={styles.ghostButtonText}>{t('booking.back')}</Text>
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 24 },
  content: { padding: 20, paddingBottom: 48, gap: 14 },
  title: { fontSize: 24, fontWeight: '700', color: '#1c1917' },
  statusRow: { flexDirection: 'row', alignItems: 'center' },
  card: {
    backgroundColor: '#fff7ed',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#fed7aa',
    padding: 14,
    gap: 8,
  },
  cardLine: { color: '#7c2d12', fontSize: 14 },
  field: { gap: 6 },
  label: { color: '#44403c', fontWeight: '600' },
  input: {
    borderWidth: 1,
    borderColor: '#e7e5e4',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    minHeight: 84,
    textAlignVertical: 'top',
    color: '#1c1917',
    backgroundColor: '#fafaf9',
  },
  inputDisabled: { backgroundColor: '#f5f5f4', color: '#78716c' },
  primaryButton: {
    backgroundColor: '#ea580c',
    minHeight: 46,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 4,
  },
  primaryButtonText: { color: '#fff', fontWeight: '700' },
  secondaryButton: {
    borderWidth: 1,
    borderColor: '#fca5a5',
    minHeight: 46,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  secondaryButtonText: { color: '#dc2626', fontWeight: '700' },
  ghostButton: {
    minHeight: 44,
    alignItems: 'center',
    justifyContent: 'center',
  },
  ghostButtonText: { color: '#78716c', fontWeight: '600' },
  disabledButton: { opacity: 0.6 },
  errorTitle: { fontSize: 20, fontWeight: '700', color: '#1c1917' },
  errorText: { color: '#78716c', textAlign: 'center', marginTop: 8 },
  retryButton: {
    marginTop: 14,
    backgroundColor: '#ea580c',
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  retryButtonText: { color: '#fff', fontWeight: '600' },
})
