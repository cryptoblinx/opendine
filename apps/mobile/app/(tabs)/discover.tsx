import { useMemo, useState } from 'react'
import {
  View, Text, StyleSheet, FlatList, TouchableOpacity,
  TextInput, SafeAreaView, ActivityIndicator, Image, RefreshControl,
} from 'react-native'
import { useQuery } from '@tanstack/react-query'
import { router } from 'expo-router'
import { api, getErrorMessage } from '@/lib/api'
import type { Restaurant } from '@opendine/types'
import { t } from '@/i18n'

const PRICE_LABELS = ['', '€', '€€', '€€€', '€€€€']

export default function DiscoverScreen() {
  const [city, setCity] = useState('')
  const [search, setSearch] = useState('')

  const { data, isLoading, isError, error, refetch, isRefetching } = useQuery({
    queryKey: ['restaurants'],
    queryFn: () => api.get('/restaurants', { params: { size: 50 } }).then((r) => r.data),
  })

  const allRestaurants: Restaurant[] = useMemo(() => data?.items ?? [], [data])
  // City chips come from the restaurants the API returns, so any deployment
  // shows its own cities.
  const cities = useMemo(
    () => Array.from(new Set(allRestaurants.map((r) => r.city).filter(Boolean))).sort(),
    [allRestaurants]
  )
  const restaurants = allRestaurants.filter(
    (r) =>
      (!city || r.city === city) &&
      (!search || r.name.toLowerCase().includes(search.toLowerCase()))
  )

  return (
    <SafeAreaView style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.greeting}>🍽️ OpenDine</Text>
        <Text style={styles.subtitle}>{t('discover.subtitle')}</Text>
      </View>

      {/* Search */}
      <View style={styles.searchContainer}>
        <TextInput
          style={styles.searchInput}
          value={search}
          onChangeText={setSearch}
          placeholder={t('discover.searchPlaceholder')}
          placeholderTextColor="#a8a29e"
        />
      </View>

      {/* City filter */}
      <View>
        <FlatList
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.cityList}
          data={['', ...cities]}
          keyExtractor={(item) => item}
          renderItem={({ item }) => (
            <TouchableOpacity
              style={[styles.cityChip, city === item && styles.cityChipActive]}
              onPress={() => setCity(item)}
            >
              <Text style={[styles.cityChipText, city === item && styles.cityChipTextActive]}>
                {item || t('discover.allCities')}
              </Text>
            </TouchableOpacity>
          )}
        />
      </View>

      {/* Results */}
      {isLoading ? (
        <ActivityIndicator style={{ marginTop: 40 }} color="#ea580c" />
      ) : isError ? (
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>{t('common.error')}</Text>
          <Text style={styles.emptyText}>{getErrorMessage(error)}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={() => refetch()}>
            <Text style={styles.retryButtonText}>{t('common.retry')}</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <FlatList
          data={restaurants}
          keyExtractor={(r) => r.id}
          contentContainerStyle={styles.list}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor="#ea580c" />
          }
          ListEmptyComponent={
            <View style={styles.empty}>
              <Text style={styles.emptyText}>{t('discover.empty')}</Text>
            </View>
          }
          renderItem={({ item: r }) => (
            <TouchableOpacity
              style={styles.card}
              onPress={() => router.push(`/restaurant/${r.id}`)}
              activeOpacity={0.85}
            >
              {r.cover_image_url ? (
                <Image source={{ uri: r.cover_image_url }} style={styles.cardImage} />
              ) : (
                <View style={[styles.cardImage, styles.imagePlaceholder]}>
                  <Text style={styles.imagePlaceholderText}>🍽️</Text>
                </View>
              )}
              <View style={styles.cardBody}>
                <View style={styles.cardTop}>
                  <Text style={styles.cardName} numberOfLines={1}>{r.name}</Text>
                  <Text style={styles.cardPrice}>{PRICE_LABELS[r.price_range]}</Text>
                </View>
                <View style={styles.cardMeta}>
                  <Text style={styles.cardCity}>{r.city}</Text>
                  <Text style={styles.cardDot}>·</Text>
                  <Text style={styles.cardCuisine}>{r.cuisine_type}</Text>
                </View>
              </View>
            </TouchableOpacity>
          )}
        />
      )}
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fafaf9' },
  header: { paddingHorizontal: 20, paddingTop: 16, paddingBottom: 12 },
  greeting: { fontSize: 26, fontWeight: '700', color: '#1c1917' },
  subtitle: { fontSize: 15, color: '#78716c', marginTop: 2 },
  searchContainer: { paddingHorizontal: 20, marginBottom: 12 },
  searchInput: {
    backgroundColor: '#fff',
    borderRadius: 12,
    paddingHorizontal: 16,
    paddingVertical: 12,
    fontSize: 15,
    color: '#1c1917',
    borderWidth: 1,
    borderColor: '#e7e5e4',
  },
  cityList: { paddingHorizontal: 20, gap: 8, paddingBottom: 12 },
  cityChip: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    backgroundColor: '#fff',
    borderWidth: 1,
    borderColor: '#e7e5e4',
  },
  cityChipActive: { backgroundColor: '#ea580c', borderColor: '#ea580c' },
  cityChipText: { fontSize: 13, color: '#44403c', fontWeight: '500' },
  cityChipTextActive: { color: '#fff' },
  list: { paddingHorizontal: 20, paddingTop: 4, paddingBottom: 100, gap: 12 },
  card: {
    backgroundColor: '#fff',
    borderRadius: 16,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#f5f5f4',
    shadowColor: '#000',
    shadowOpacity: 0.04,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },
  cardImage: { width: '100%', height: 160, resizeMode: 'cover' },
  imagePlaceholder: {
    backgroundColor: '#fff7ed',
    justifyContent: 'center',
    alignItems: 'center',
  },
  imagePlaceholderText: { fontSize: 40 },
  cardBody: { padding: 14 },
  cardTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  cardName: { fontSize: 17, fontWeight: '600', color: '#1c1917', flex: 1, marginRight: 8 },
  cardPrice: { fontSize: 14, color: '#ea580c', fontWeight: '600' },
  cardMeta: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 4 },
  cardCity: { fontSize: 13, color: '#78716c' },
  cardDot: { color: '#d4d0cb' },
  cardCuisine: { fontSize: 13, color: '#78716c', textTransform: 'capitalize' },
  empty: { alignItems: 'center', paddingTop: 60 },
  emptyTitle: { color: '#1c1917', fontSize: 18, fontWeight: '600', marginBottom: 4 },
  emptyText: { color: '#a8a29e', fontSize: 15 },
  retryButton: {
    marginTop: 12,
    backgroundColor: '#ea580c',
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  retryButtonText: { color: '#fff', fontWeight: '600' },
})
