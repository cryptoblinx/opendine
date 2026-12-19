import { useEffect, useMemo, useState } from 'react'
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Image,
  SafeAreaView,
  ActivityIndicator,
  Alert,
  TextInput,
} from 'react-native'
import { useLocalSearchParams, router } from 'expo-router'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { StarRow } from '@/components/StarRow'
import type { AvailabilityResponse, AvailabilitySlot, PublicRestaurant, Review } from '@opendine/types'
import { format } from 'date-fns'
import { dateLocale, t } from '@/i18n'

const PRICE_LABELS = ['', '€', '€€', '€€€', '€€€€']
const DAY_NAMES = ['Lunes', 'Martes', 'Miercoles', 'Jueves', 'Viernes', 'Sabado', 'Domingo']
// Zones a diner may pick, when the restaurant lets them choose (same list as the API).
const DINER_ZONES = ['indoor', 'outdoor', 'terrace', 'bar', 'private', 'other']
const WAITLIST_FALLBACK_TIMES = ['12:30', '13:00', '13:30', '14:00', '20:00', '20:30', '21:00', '21:30']

function toLocalISODate(d: Date): string {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function isTimeValue(value: string): boolean {
  return /^\d{2}:\d{2}$/.test(value)
}

export default function RestaurantDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const { user } = useAuthStore()
  const [selectedDate, setSelectedDate] = useState(toLocalISODate(new Date()))
  const [partySize, setPartySize] = useState(2)
  // Terrace, inside...: null is "no preference". Asked only if the restaurant offers it.
  const [zone, setZone] = useState<string | null>(null)
  const [waitlistTime, setWaitlistTime] = useState('')
  const [waitlistNotes, setWaitlistNotes] = useState('')

  const {
    data: restaurant,
    isLoading,
    isError: restaurantError,
    error: restaurantErrorValue,
    refetch: refetchRestaurant,
  } = useQuery<PublicRestaurant>({
    queryKey: ['restaurant', id],
    queryFn: () => api.get(`/restaurants/${id}`).then((r) => r.data),
    enabled: !!id,
  })

  const {
    data: availability,
    isLoading: availabilityLoading,
    isError: availabilityError,
    error: availabilityErrorValue,
    refetch: refetchAvailability,
  } = useQuery<AvailabilityResponse>({
    queryKey: ['availability', id, selectedDate, partySize, zone],
    queryFn: () =>
      api
        .get('/availability', {
          params: { restaurant_id: id, date: selectedDate, party_size: partySize, ...(zone ? { zone } : {}) },
        })
        .then((r) => r.data),
    enabled: !!restaurant?.id,
  })

  const { data: reviews = [] } = useQuery<Review[]>({
    queryKey: ['restaurant-reviews', id],
    queryFn: () => api.get(`/restaurants/${id}/reviews`).then((r) => r.data),
    enabled: !!id,
  })

  const waitlistTimeOptions = useMemo(() => {
    const suggested = (availability?.suggested_alternatives ?? []).filter((v: string) => isTimeValue(v))
    if (suggested.length > 0) return suggested.slice(0, 8)
    return WAITLIST_FALLBACK_TIMES
  }, [availability?.suggested_alternatives])

  useEffect(() => {
    if (!waitlistTimeOptions.includes(waitlistTime)) {
      setWaitlistTime(waitlistTimeOptions[0] ?? '')
    }
  }, [waitlistTime, waitlistTimeOptions])

  const joinWaitlistMutation = useMutation({
    mutationFn: () =>
      api.post('/waitlist', {
        restaurant_id: id,
        requested_date: selectedDate,
        requested_time: waitlistTime,
        party_size: partySize,
        notes: waitlistNotes.trim() || undefined,
      }),
    onSuccess: () => {
      Alert.alert(
        t('restaurant.waitlistSuccessTitle'),
        t('restaurant.waitlistSuccessBody', { date: selectedDate, time: waitlistTime }),
        [{ text: t('booking.viewReservations'), onPress: () => router.push('/(tabs)/reservations') }]
      )
      setWaitlistNotes('')
    },
    onError: (error) => {
      Alert.alert(t('common.error'), getErrorMessage(error))
    },
  })

  // Zones with a table for this group, from the last availability answer: kept
  // while the next one loads, so the buttons do not jump.
  const [offeredZones, setOfferedZones] = useState<string[]>([])
  useEffect(() => {
    if (!availability) return
    const zones = availability.zones ?? []
    setOfferedZones(zones)
    // Picked terrace, then changed to a group the terrace cannot seat.
    if (zone && !zones.includes(zone)) setZone(null)
  }, [availability, zone])

  const availableSlots: AvailabilitySlot[] = (availability?.slots ?? []).filter(
    (slot: AvailabilitySlot) => slot.available
  )

  const avgRating = reviews.length > 0 ? reviews.reduce((sum, review) => sum + review.rating, 0) / reviews.length : 0

  if (isLoading) {
    return (
      <SafeAreaView style={styles.container}>
        <ActivityIndicator style={{ marginTop: 80 }} color="#ea580c" />
      </SafeAreaView>
    )
  }

  if (!restaurant || restaurantError) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.centered}>
          <Text style={styles.errorTitle}>{t('restaurant.notFound')}</Text>
          {restaurantErrorValue ? (
            <Text style={styles.errorText}>{getErrorMessage(restaurantErrorValue)}</Text>
          ) : null}
          <TouchableOpacity style={styles.retryButton} onPress={() => refetchRestaurant()}>
            <Text style={styles.retryButtonText}>{t('common.retry')}</Text>
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    )
  }

  const zoneOptions = restaurant.diner_zone_choice
    ? offeredZones.filter((z) => DINER_ZONES.includes(z))
    : []

  const dates = Array.from({ length: 7 }, (_, idx) => {
    const d = new Date()
    d.setDate(d.getDate() + idx)
    return toLocalISODate(d)
  })

  function handleBook(time: string) {
    if (!user) {
      const redirect = `/booking/${id}?date=${selectedDate}&time=${time}&party_size=${partySize}${zone ? `&zone=${zone}` : ''}`
      router.push({
        pathname: '/(auth)/login',
        params: { redirect },
      })
      return
    }

    router.push({
      pathname: '/booking/[restaurantId]',
      params: { restaurantId: id, date: selectedDate, time, party_size: String(partySize), ...(zone ? { zone } : {}) },
    })
  }

  function handleJoinWaitlist() {
    if (!user) {
      Alert.alert(t('auth.loginRequired'), t('restaurant.loginToJoinWaitlist'), [
        { text: t('common.cancel'), style: 'cancel' },
        {
          text: t('auth.loginTitle'),
          onPress: () =>
            router.push({
              pathname: '/(auth)/login',
              params: { redirect: `/restaurant/${id}` },
            }),
        },
      ])
      return
    }
    if (!waitlistTime) {
      Alert.alert(t('common.error'), t('restaurant.preferredTimeRequired'))
      return
    }
    joinWaitlistMutation.mutate()
  }

  return (
    <ScrollView style={styles.container} showsVerticalScrollIndicator={false}>
      {restaurant.cover_image_url ? (
        <Image source={{ uri: restaurant.cover_image_url }} style={styles.heroImage} />
      ) : (
        <View style={[styles.heroImage, styles.heroPlaceholder]}>
          <Text style={{ fontSize: 60 }}>🍽️</Text>
        </View>
      )}

      <View style={styles.content}>
        <View style={styles.titleRow}>
          <Text style={styles.name}>{restaurant.name}</Text>
          <Text style={styles.price}>{PRICE_LABELS[restaurant.price_range]}</Text>
        </View>
        <Text style={styles.meta}>
          {restaurant.city} · {restaurant.cuisine_type}
        </Text>

        {reviews.length > 0 ? (
          <View style={styles.ratingRow}>
            <StarRow rating={Math.round(avgRating)} />
            <Text style={styles.ratingText}>
              {avgRating.toFixed(1)} ({t('restaurant.reviewCount', { count: reviews.length })})
            </Text>
          </View>
        ) : null}

        {restaurant.description ? <Text style={styles.description}>{restaurant.description}</Text> : null}

        {restaurant.images && restaurant.images.length > 1 ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>{t('restaurant.photosTitle')}</Text>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.galleryRow}>
              {restaurant.images.slice(0, 8).map((img) => (
                <Image key={img.id} source={{ uri: img.url }} style={styles.galleryImage} />
              ))}
            </ScrollView>
          </View>
        ) : null}

        {restaurant.hours && restaurant.hours.length > 0 ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>{t('restaurant.schedule')}</Text>
            {restaurant.hours.map((hour) => (
              <View key={hour.id} style={styles.hoursRow}>
                <Text style={styles.dayName}>{DAY_NAMES[hour.day_of_week]}</Text>
                <Text style={styles.hoursText}>
                  {hour.is_closed ? t('restaurant.closed') : `${hour.opens_at} - ${hour.closes_at}`}
                </Text>
              </View>
            ))}
          </View>
        ) : null}

        <View style={styles.section}>
          <Text style={styles.sectionTitle}>{t('restaurant.bookTable')}</Text>

          <Text style={styles.fieldLabel}>{t('restaurant.guestsLabel')}</Text>
          <View style={styles.partySizeRow}>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((size) => (
              <TouchableOpacity
                key={size}
                style={[styles.sizeBtn, partySize === size && styles.sizeBtnActive]}
                onPress={() => setPartySize(size)}
              >
                <Text style={[styles.sizeBtnText, partySize === size && styles.sizeBtnTextActive]}>{size}</Text>
              </TouchableOpacity>
            ))}
          </View>

          {zoneOptions.length > 0 && (
            <>
              <Text style={styles.fieldLabel}>{t('restaurant.zoneLabel')}</Text>
              <View style={styles.partySizeRow}>
                {[null, ...zoneOptions].map((z) => (
                  <TouchableOpacity
                    key={z ?? 'any'}
                    style={[styles.zoneBtn, zone === z && styles.sizeBtnActive]}
                    onPress={() => setZone(z)}
                    accessibilityRole="radio"
                    accessibilityState={{ checked: zone === z }}
                  >
                    <Text style={[styles.sizeBtnText, zone === z && styles.sizeBtnTextActive]}>
                      {z ? t(`restaurant.zones.${z}`) : t('restaurant.zoneAny')}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
            </>
          )}

          <Text style={styles.fieldLabel}>{t('restaurant.dateLabel')}</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.dateScroll}>
            <View style={styles.dateRow}>
              {dates.map((dateValue) => {
                const dateObj = new Date(`${dateValue}T00:00:00`)
                return (
                  <TouchableOpacity
                    key={dateValue}
                    style={[styles.dateBtn, selectedDate === dateValue && styles.dateBtnActive]}
                    onPress={() => setSelectedDate(dateValue)}
                  >
                    <Text style={[styles.dateBtnDay, selectedDate === dateValue && styles.dateBtnTextActive]}>
                      {format(dateObj, 'EEE', { locale: dateLocale() })}
                    </Text>
                    <Text style={[styles.dateBtnNum, selectedDate === dateValue && styles.dateBtnTextActive]}>
                      {format(dateObj, 'd')}
                    </Text>
                  </TouchableOpacity>
                )
              })}
            </View>
          </ScrollView>

          <Text style={styles.fieldLabel}>{t('restaurant.availableSlots')}</Text>
          {availabilityLoading ? (
            <ActivityIndicator style={{ marginVertical: 20 }} color="#ea580c" />
          ) : availabilityError ? (
            <View style={styles.noSlots}>
              <Text style={styles.noSlotsText}>{t('restaurant.availabilityError')}</Text>
              <Text style={styles.noSlotsSubText}>{getErrorMessage(availabilityErrorValue)}</Text>
              <TouchableOpacity style={styles.retryOutlineButton} onPress={() => refetchAvailability()}>
                <Text style={styles.retryOutlineButtonText}>{t('common.retry')}</Text>
              </TouchableOpacity>
            </View>
          ) : availableSlots.length === 0 ? (
            <>
              <View style={styles.noSlots}>
                <Text style={styles.noSlotsText}>{t('restaurant.noSlots')}</Text>
              </View>

              <View style={styles.waitlistCard}>
                <Text style={styles.waitlistTitle}>{t('restaurant.waitlistTitle')}</Text>
                <Text style={styles.waitlistSubtitle}>{t('restaurant.waitlistSubtitle')}</Text>

                <Text style={styles.fieldLabel}>{t('restaurant.preferredTimeLabel')}</Text>
                <View style={styles.timeChipRow}>
                  {waitlistTimeOptions.map((timeOption) => (
                    <TouchableOpacity
                      key={timeOption}
                      style={[styles.timeChip, waitlistTime === timeOption && styles.timeChipActive]}
                      onPress={() => setWaitlistTime(timeOption)}
                    >
                      <Text style={[styles.timeChipText, waitlistTime === timeOption && styles.timeChipTextActive]}>
                        {timeOption}
                      </Text>
                    </TouchableOpacity>
                  ))}
                </View>

                <Text style={styles.fieldLabel}>{t('restaurant.waitlistNotes')}</Text>
                <TextInput
                  value={waitlistNotes}
                  onChangeText={setWaitlistNotes}
                  style={styles.waitlistNotesInput}
                  placeholder={t('restaurant.waitlistNotesPlaceholder')}
                  placeholderTextColor="#a8a29e"
                  multiline
                  numberOfLines={3}
                />

                <TouchableOpacity
                  style={[styles.waitlistButton, joinWaitlistMutation.isPending && styles.disabledButton]}
                  onPress={handleJoinWaitlist}
                  disabled={joinWaitlistMutation.isPending}
                >
                  {joinWaitlistMutation.isPending ? (
                    <ActivityIndicator color="#fff" />
                  ) : (
                    <Text style={styles.waitlistButtonText}>{t('restaurant.joinWaitlist')}</Text>
                  )}
                </TouchableOpacity>
              </View>
            </>
          ) : (
            <View style={styles.slotsGrid}>
              {availableSlots.slice(0, 12).map((slot) => (
                <TouchableOpacity key={slot.time} style={styles.slotBtn} onPress={() => handleBook(slot.time)}>
                  <Text style={styles.slotBtnText}>{slot.time}</Text>
                </TouchableOpacity>
              ))}
            </View>
          )}
        </View>

        {restaurant.reservation_policy ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>{t('restaurant.policy')}</Text>
            <Text style={styles.policyText}>{restaurant.reservation_policy}</Text>
          </View>
        ) : null}

        {reviews.length > 0 ? (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>{t('restaurant.reviewsTitle')}</Text>
            {reviews.slice(0, 5).map((review) => (
              <View key={review.id} style={styles.reviewCard}>
                <View style={styles.reviewHeader}>
                  <StarRow rating={review.rating} size={13} />
                  <Text style={styles.reviewDate}>
                    {new Date(review.created_at).toLocaleDateString('es-ES', { month: 'short', year: 'numeric' })}
                  </Text>
                </View>
                {review.comment ? <Text style={styles.reviewComment}>{review.comment}</Text> : null}
              </View>
            ))}
          </View>
        ) : null}
      </View>
    </ScrollView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 24 },
  heroImage: { width: '100%', height: 240, resizeMode: 'cover' },
  heroPlaceholder: { backgroundColor: '#fff7ed', justifyContent: 'center', alignItems: 'center' },
  content: { padding: 20, paddingBottom: 60 },
  titleRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 4 },
  name: { fontSize: 24, fontWeight: '700', color: '#1c1917', flex: 1, marginRight: 8 },
  price: { fontSize: 16, color: '#ea580c', fontWeight: '600' },
  meta: { fontSize: 14, color: '#78716c', marginBottom: 8 },
  ratingRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 12 },
  ratingText: { fontSize: 13, color: '#78716c' },
  description: { fontSize: 15, color: '#44403c', lineHeight: 22, marginBottom: 4, marginTop: 4 },
  section: { marginTop: 24, borderTopWidth: 1, borderTopColor: '#f5f5f4', paddingTop: 20 },
  sectionTitle: { fontSize: 18, fontWeight: '600', color: '#1c1917', marginBottom: 12 },
  galleryRow: { gap: 10, paddingBottom: 4 },
  galleryImage: { width: 112, height: 84, borderRadius: 10, backgroundColor: '#f5f5f4' },
  hoursRow: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 4 },
  dayName: { fontSize: 14, color: '#44403c', fontWeight: '500', width: 90 },
  hoursText: { fontSize: 14, color: '#78716c' },
  fieldLabel: { fontSize: 14, fontWeight: '500', color: '#44403c', marginBottom: 10, marginTop: 16 },
  partySizeRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  sizeBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: '#f5f5f4',
    justifyContent: 'center',
    alignItems: 'center',
  },
  sizeBtnActive: { backgroundColor: '#ea580c' },
  zoneBtn: {
    height: 44,
    paddingHorizontal: 16,
    borderRadius: 22,
    backgroundColor: '#f5f5f4',
    alignItems: 'center',
    justifyContent: 'center',
  },
  sizeBtnText: { fontSize: 15, color: '#44403c', fontWeight: '500' },
  sizeBtnTextActive: { color: '#fff' },
  dateScroll: { marginHorizontal: -4 },
  dateRow: { flexDirection: 'row', gap: 8, paddingHorizontal: 4 },
  dateBtn: {
    width: 52,
    paddingVertical: 10,
    borderRadius: 12,
    backgroundColor: '#f5f5f4',
    alignItems: 'center',
  },
  dateBtnActive: { backgroundColor: '#ea580c' },
  dateBtnDay: { fontSize: 11, color: '#78716c', textTransform: 'capitalize' },
  dateBtnNum: { fontSize: 18, fontWeight: '600', color: '#1c1917', marginTop: 2 },
  dateBtnTextActive: { color: '#fff' },
  noSlots: {
    padding: 16,
    backgroundColor: '#fafaf9',
    borderRadius: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#f5f5f4',
  },
  noSlotsText: { fontSize: 14, color: '#44403c', textAlign: 'center' },
  noSlotsSubText: { fontSize: 13, color: '#78716c', textAlign: 'center', marginTop: 6 },
  slotsGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  slotBtn: {
    paddingHorizontal: 18,
    paddingVertical: 12,
    backgroundColor: '#fff7ed',
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#fed7aa',
    minHeight: 44,
  },
  slotBtnText: { fontSize: 15, color: '#ea580c', fontWeight: '600' },
  waitlistCard: {
    marginTop: 12,
    borderWidth: 1,
    borderColor: '#fed7aa',
    backgroundColor: '#fff7ed',
    borderRadius: 12,
    padding: 14,
  },
  waitlistTitle: { fontSize: 16, fontWeight: '700', color: '#9a3412' },
  waitlistSubtitle: { marginTop: 4, color: '#7c2d12', fontSize: 13, lineHeight: 18 },
  timeChipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  timeChip: {
    minHeight: 40,
    minWidth: 64,
    justifyContent: 'center',
    alignItems: 'center',
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#fdba74',
    backgroundColor: '#fff',
    paddingHorizontal: 10,
  },
  timeChipActive: { backgroundColor: '#ea580c', borderColor: '#ea580c' },
  timeChipText: { color: '#9a3412', fontWeight: '600' },
  timeChipTextActive: { color: '#fff' },
  waitlistNotesInput: {
    borderWidth: 1,
    borderColor: '#fdba74',
    borderRadius: 10,
    backgroundColor: '#fff',
    color: '#1c1917',
    paddingHorizontal: 10,
    paddingVertical: 10,
    textAlignVertical: 'top',
    minHeight: 84,
  },
  waitlistButton: {
    marginTop: 14,
    minHeight: 46,
    borderRadius: 12,
    backgroundColor: '#ea580c',
    alignItems: 'center',
    justifyContent: 'center',
  },
  waitlistButtonText: { color: '#fff', fontSize: 15, fontWeight: '700' },
  disabledButton: { opacity: 0.6 },
  retryOutlineButton: {
    marginTop: 10,
    borderWidth: 1,
    borderColor: '#ea580c',
    borderRadius: 10,
    minHeight: 40,
    paddingHorizontal: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  retryOutlineButtonText: { color: '#ea580c', fontWeight: '600' },
  policyText: { fontSize: 14, color: '#78716c', lineHeight: 20 },
  reviewCard: {
    backgroundColor: '#fafaf9',
    borderRadius: 12,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#f5f5f4',
    gap: 6,
  },
  reviewHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  reviewDate: { fontSize: 12, color: '#a8a29e' },
  reviewComment: { fontSize: 14, color: '#44403c', lineHeight: 20 },
  errorTitle: { textAlign: 'center', color: '#1c1917', fontSize: 20, fontWeight: '700' },
  errorText: { textAlign: 'center', color: '#78716c', marginTop: 8 },
  retryButton: {
    marginTop: 14,
    backgroundColor: '#ea580c',
    minHeight: 44,
    borderRadius: 12,
    paddingHorizontal: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },
  retryButtonText: { color: '#fff', fontWeight: '600' },
})
