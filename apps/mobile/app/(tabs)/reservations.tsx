import { useMemo, useState } from 'react'
import {
  ActivityIndicator,
  Alert,
  FlatList,
  KeyboardAvoidingView,
  Modal,
  Platform,
  RefreshControl,
  SafeAreaView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native'
import { router } from 'expo-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { format, parseISO } from 'date-fns'
import type { Reservation, WaitlistEntry } from '@opendine/types'
import { api, getErrorMessage } from '@/lib/api'
import { StatusBadge } from '@/components/StatusBadge'
import { useAuthStore } from '@/store/auth'
import { dateLocale, t } from '@/i18n'

function StarPicker({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return (
    <View style={{ flexDirection: 'row', gap: 8, justifyContent: 'center', marginVertical: 12 }}>
      {[1, 2, 3, 4, 5].map((star) => (
        <TouchableOpacity
          key={star}
          onPress={() => onChange(star)}
          hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
          style={{ minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}
        >
          <Text style={{ fontSize: 36, color: star <= value ? '#f59e0b' : '#e7e5e4' }}>★</Text>
        </TouchableOpacity>
      ))}
    </View>
  )
}

function ReviewModal({
  visible,
  reservation,
  onClose,
}: {
  visible: boolean
  reservation: Reservation | null
  onClose: () => void
}) {
  const qc = useQueryClient()
  const [rating, setRating] = useState(5)
  const [comment, setComment] = useState('')

  const submitReviewMutation = useMutation({
    mutationFn: () =>
      api.post(`/restaurants/${reservation!.restaurant_id}/reviews`, {
        rating,
        comment: comment.trim() || undefined,
        reservation_id: reservation!.id,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['my-reservations'] })
      onClose()
      setRating(5)
      setComment('')
      Alert.alert(t('common.thanks'), t('reservations.reviewSent'))
    },
    onError: (error) => Alert.alert(t('common.error'), getErrorMessage(error)),
  })

  const restaurantName = (reservation?.restaurant as { name?: string } | undefined)?.name ?? 'Restaurante'

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={styles.modalOverlay}
      >
        <View style={styles.modalSheet}>
          <View style={styles.modalHandle} />

          <Text style={styles.modalTitle}>{t('reservations.rateTitle')}</Text>
          <Text style={styles.modalSubtitle}>{restaurantName}</Text>
          <StarPicker value={rating} onChange={setRating} />

          <Text style={styles.ratingLabel}>{rating > 0 ? t(`reservations.ratingLabel${rating}`) : ''}</Text>

          <TextInput
            style={styles.commentInput}
            value={comment}
            onChangeText={setComment}
            placeholder={t('reservations.commentPlaceholder')}
            placeholderTextColor="#a8a29e"
            multiline
            numberOfLines={4}
            maxLength={500}
          />

          <TouchableOpacity
            style={[styles.submitBtn, submitReviewMutation.isPending && styles.disabledButton]}
            onPress={() => submitReviewMutation.mutate()}
            disabled={submitReviewMutation.isPending}
          >
            {submitReviewMutation.isPending ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.submitBtnText}>{t('reservations.submitReview')}</Text>
            )}
          </TouchableOpacity>

          <TouchableOpacity style={styles.cancelModalBtn} onPress={onClose}>
            <Text style={styles.cancelModalBtnText}>{t('common.cancel')}</Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  )
}

type ReservationsTab = 'reservations' | 'waitlist'

export default function ReservationsScreen() {
  const { user } = useAuthStore()
  const qc = useQueryClient()
  const [reviewTarget, setReviewTarget] = useState<Reservation | null>(null)
  const [activeTab, setActiveTab] = useState<ReservationsTab>('reservations')

  const {
    data: reservations = [],
    isLoading: reservationsLoading,
    isError: reservationsError,
    error: reservationsErrorValue,
    refetch: refetchReservations,
    isRefetching: reservationsRefreshing,
  } = useQuery<Reservation[]>({
    queryKey: ['my-reservations'],
    queryFn: () => api.get('/reservations/me').then((r) => r.data),
    enabled: !!user,
  })

  const {
    data: waitlist = [],
    isLoading: waitlistLoading,
    isError: waitlistError,
    error: waitlistErrorValue,
    refetch: refetchWaitlist,
    isRefetching: waitlistRefreshing,
  } = useQuery<WaitlistEntry[]>({
    queryKey: ['my-waitlist'],
    queryFn: () => api.get('/waitlist/me').then((r) => r.data),
    enabled: !!user,
  })

  const cancelReservationMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/reservations/${id}`, { status: 'cancelled' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['my-reservations'] }),
    onError: (error) => Alert.alert(t('common.error'), getErrorMessage(error)),
  })

  const cancelWaitlistMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/waitlist/${id}`, { status: 'cancelled' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['my-waitlist'] }),
    onError: (error) => Alert.alert(t('common.error'), getErrorMessage(error)),
  })

  const sortedReservations = useMemo(
    () =>
      [...reservations].sort((a, b) => {
        const aDate = new Date(`${a.reservation_date}T${String(a.reservation_start).slice(0, 5)}:00`).getTime()
        const bDate = new Date(`${b.reservation_date}T${String(b.reservation_start).slice(0, 5)}:00`).getTime()
        return bDate - aDate
      }),
    [reservations]
  )

  function confirmCancelReservation(id: string) {
    Alert.alert(t('reservations.cancelTitle'), t('reservations.cancelConfirm'), [
      { text: t('common.no'), style: 'cancel' },
      {
        text: t('reservations.cancelYes'),
        style: 'destructive',
        onPress: () => cancelReservationMutation.mutate(id),
      },
    ])
  }

  function confirmCancelWaitlist(id: string) {
    Alert.alert(t('waitlist.cancelTitle'), t('waitlist.cancelConfirm'), [
      { text: t('common.no'), style: 'cancel' },
      {
        text: t('waitlist.cancelYes'),
        style: 'destructive',
        onPress: () => cancelWaitlistMutation.mutate(id),
      },
    ])
  }

  function renderReservationItem(item: Reservation) {
    const dateStr =
      typeof item.reservation_date === 'string'
        ? format(parseISO(item.reservation_date), 'PPP', { locale: dateLocale() })
        : String(item.reservation_date)
    const restaurantName = (item.restaurant as { name?: string } | undefined)?.name ?? 'Restaurante'

    return (
      <TouchableOpacity
        style={styles.card}
        activeOpacity={0.85}
        onPress={() => router.push(`/reservation/${item.id}`)}
      >
        <View style={styles.cardHeader}>
          <View style={{ flex: 1, marginRight: 8 }}>
            <Text style={styles.restaurantName}>{restaurantName}</Text>
            <Text style={styles.dateText}>{dateStr}</Text>
          </View>
          <StatusBadge status={item.status} />
        </View>

        <View style={styles.details}>
          <Text style={styles.detail}>🕐 {String(item.reservation_start).slice(0, 5)}</Text>
          <Text style={styles.detail}>👥 {t('reservations.guests', { count: item.party_size })}</Text>
          {(item.table as { name?: string } | undefined)?.name ? (
            <Text style={styles.detail}>🪑 {t('reservations.table', { name: (item.table as { name: string }).name })}</Text>
          ) : null}
        </View>

        <View style={styles.actions}>
          {item.status === 'confirmed' ? (
            <TouchableOpacity style={styles.cancelBtn} onPress={() => confirmCancelReservation(item.id)}>
              <Text style={styles.cancelBtnText}>{t('reservations.cancelTitle')}</Text>
            </TouchableOpacity>
          ) : null}
          {item.status === 'completed' ? (
            <TouchableOpacity style={styles.reviewBtn} onPress={() => setReviewTarget(item)}>
              <Text style={styles.reviewBtnText}>{t('reservations.reviewBtn')}</Text>
            </TouchableOpacity>
          ) : null}
        </View>
      </TouchableOpacity>
    )
  }

  function renderWaitlistItem(item: WaitlistEntry) {
    const dateStr =
      typeof item.requested_date === 'string'
        ? format(parseISO(item.requested_date), 'PPP', { locale: dateLocale() })
        : String(item.requested_date)
    const canCancel = item.status === 'waiting' || item.status === 'notified'

    return (
      <View style={styles.card}>
        <View style={styles.cardHeader}>
          <View style={{ flex: 1, marginRight: 8 }}>
            <Text style={styles.restaurantName}>{t('waitlist.entryTitle')}</Text>
            <Text style={styles.dateText}>
              {dateStr} · {item.requested_time}
            </Text>
          </View>
          <StatusBadge status={item.status} />
        </View>
        <Text style={styles.detail}>👥 {t('waitlist.partySize', { count: item.party_size })}</Text>
        {item.notes ? <Text style={styles.waitlistNotes}>{item.notes}</Text> : null}
        {canCancel ? (
          <View style={styles.actions}>
            <TouchableOpacity style={styles.cancelBtn} onPress={() => confirmCancelWaitlist(item.id)}>
              <Text style={styles.cancelBtnText}>{t('waitlist.cancelAction')}</Text>
            </TouchableOpacity>
          </View>
        ) : null}
      </View>
    )
  }

  if (!user) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <Text style={styles.emptyTitle}>{t('auth.loginRequired')}</Text>
          <Text style={styles.emptySubtitle}>{t('auth.loginRequiredMsg')}</Text>
          <TouchableOpacity style={styles.loginBtn} onPress={() => router.push('/(auth)/login')}>
            <Text style={styles.loginBtnText}>{t('auth.loginTitle')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  const loading = activeTab === 'reservations' ? reservationsLoading : waitlistLoading
  const hasError = activeTab === 'reservations' ? reservationsError : waitlistError
  const errorMessage = getErrorMessage(
    activeTab === 'reservations' ? reservationsErrorValue : waitlistErrorValue
  )
  const refreshing = activeTab === 'reservations' ? reservationsRefreshing : waitlistRefreshing
  const onRefresh = activeTab === 'reservations' ? refetchReservations : refetchWaitlist

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>{t('reservations.title')}</Text>
      </View>

      <View style={styles.tabsRow}>
        <TouchableOpacity
          style={[styles.segment, activeTab === 'reservations' && styles.segmentActive]}
          onPress={() => setActiveTab('reservations')}
        >
          <Text style={[styles.segmentText, activeTab === 'reservations' && styles.segmentTextActive]}>
            {t('reservations.tabReservations')}
          </Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.segment, activeTab === 'waitlist' && styles.segmentActive]}
          onPress={() => setActiveTab('waitlist')}
        >
          <Text style={[styles.segmentText, activeTab === 'waitlist' && styles.segmentTextActive]}>
            {t('waitlist.tab')}
          </Text>
        </TouchableOpacity>
      </View>

      {loading ? (
        <ActivityIndicator style={{ marginTop: 40 }} color="#ea580c" />
      ) : hasError ? (
        <View style={styles.centered}>
          <Text style={styles.emptyTitle}>{t('common.error')}</Text>
          <Text style={styles.emptySubtitle}>{errorMessage}</Text>
          <TouchableOpacity style={styles.loginBtn} onPress={() => onRefresh()}>
            <Text style={styles.loginBtnText}>{t('common.retry')}</Text>
          </TouchableOpacity>
        </View>
      ) : activeTab === 'reservations' && sortedReservations.length === 0 ? (
        <View style={styles.centered}>
          <Text style={styles.emptyTitle}>{t('reservations.emptyTitle')}</Text>
          <Text style={styles.emptySubtitle}>{t('reservations.emptySubtitle')}</Text>
          <TouchableOpacity style={styles.discoverBtn} onPress={() => router.push('/(tabs)/discover')}>
            <Text style={styles.discoverBtnText}>{t('reservations.discover')}</Text>
          </TouchableOpacity>
        </View>
      ) : activeTab === 'waitlist' && waitlist.length === 0 ? (
        <View style={styles.centered}>
          <Text style={styles.emptyTitle}>{t('waitlist.emptyTitle')}</Text>
          <Text style={styles.emptySubtitle}>{t('waitlist.emptySubtitle')}</Text>
          <TouchableOpacity style={styles.discoverBtn} onPress={() => router.push('/(tabs)/discover')}>
            <Text style={styles.discoverBtnText}>{t('reservations.discover')}</Text>
          </TouchableOpacity>
        </View>
      ) : activeTab === 'reservations' ? (
        <FlatList
          data={sortedReservations}
          key="reservations"
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#ea580c" />}
          renderItem={({ item }) => renderReservationItem(item)}
        />
      ) : (
        <FlatList
          data={waitlist}
          key="waitlist"
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#ea580c" />}
          renderItem={({ item }) => renderWaitlistItem(item)}
        />
      )}

      <ReviewModal
        visible={reviewTarget !== null}
        reservation={reviewTarget}
        onClose={() => setReviewTarget(null)}
      />
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fafaf9' },
  header: { paddingHorizontal: 20, paddingTop: 16, paddingBottom: 12 },
  title: { fontSize: 26, fontWeight: '700', color: '#1c1917' },
  tabsRow: {
    paddingHorizontal: 20,
    flexDirection: 'row',
    gap: 8,
    marginBottom: 6,
  },
  segment: {
    flex: 1,
    minHeight: 40,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#e7e5e4',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#fff',
  },
  segmentActive: { backgroundColor: '#ea580c', borderColor: '#ea580c' },
  segmentText: { color: '#44403c', fontWeight: '600' },
  segmentTextActive: { color: '#fff' },
  list: { paddingHorizontal: 20, paddingTop: 6, paddingBottom: 100, gap: 12 },
  card: {
    backgroundColor: '#fff',
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: '#f5f5f4',
    gap: 12,
  },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' },
  restaurantName: { fontSize: 16, fontWeight: '600', color: '#1c1917', marginBottom: 2 },
  dateText: { fontSize: 13, color: '#78716c' },
  details: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  detail: { fontSize: 13, color: '#44403c' },
  waitlistNotes: { fontSize: 13, color: '#57534e' },
  actions: { gap: 8 },
  cancelBtn: {
    borderWidth: 1,
    borderColor: '#fca5a5',
    borderRadius: 8,
    paddingVertical: 10,
    alignItems: 'center',
    minHeight: 42,
  },
  cancelBtnText: { color: '#dc2626', fontSize: 14, fontWeight: '500' },
  reviewBtn: {
    borderWidth: 1,
    borderColor: '#fed7aa',
    borderRadius: 8,
    paddingVertical: 10,
    alignItems: 'center',
    backgroundColor: '#fff7ed',
    minHeight: 42,
  },
  reviewBtnText: { color: '#ea580c', fontSize: 14, fontWeight: '600' },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 40, gap: 12 },
  emptyTitle: { fontSize: 20, fontWeight: '600', color: '#1c1917' },
  emptySubtitle: { fontSize: 14, color: '#78716c', textAlign: 'center' },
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
  discoverBtn: {
    backgroundColor: '#fff7ed',
    borderRadius: 12,
    paddingHorizontal: 24,
    paddingVertical: 12,
    marginTop: 8,
    minHeight: 44,
    justifyContent: 'center',
  },
  discoverBtnText: { color: '#ea580c', fontWeight: '600' },
  modalOverlay: {
    flex: 1,
    justifyContent: 'flex-end',
    backgroundColor: 'rgba(0,0,0,0.4)',
  },
  modalSheet: {
    backgroundColor: '#fff',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    padding: 24,
    paddingBottom: 40,
    gap: 4,
  },
  modalHandle: {
    width: 40,
    height: 4,
    borderRadius: 2,
    backgroundColor: '#e7e5e4',
    alignSelf: 'center',
    marginBottom: 16,
  },
  modalTitle: { fontSize: 20, fontWeight: '700', color: '#1c1917', textAlign: 'center' },
  modalSubtitle: { fontSize: 14, color: '#78716c', textAlign: 'center', marginBottom: 4 },
  ratingLabel: {
    fontSize: 15,
    color: '#ea580c',
    fontWeight: '600',
    textAlign: 'center',
    minHeight: 22,
  },
  commentInput: {
    borderWidth: 1,
    borderColor: '#e7e5e4',
    borderRadius: 12,
    padding: 14,
    fontSize: 14,
    color: '#1c1917',
    backgroundColor: '#fafaf9',
    textAlignVertical: 'top',
    minHeight: 100,
    marginTop: 8,
  },
  submitBtn: {
    backgroundColor: '#ea580c',
    borderRadius: 14,
    paddingVertical: 15,
    alignItems: 'center',
    marginTop: 16,
    minHeight: 46,
    justifyContent: 'center',
  },
  submitBtnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  cancelModalBtn: { alignItems: 'center', paddingVertical: 10, minHeight: 44, justifyContent: 'center' },
  cancelModalBtnText: { color: '#78716c', fontSize: 15 },
  disabledButton: { opacity: 0.6 },
})
