'use client'

import { useEffect, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { User } from '@opendine/types'
import { api } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { PhoneVerification } from './PhoneVerification'

export const ME_PHONE_KEY = ['me-phone']
const SIGNUP_PARAM = 'verify-phone'

/**
 * The phone block on /my-bookings. The account comes fresh from the API (the
 * stored user may predate a verification) and lives in one place, the query
 * cache; the auth store mirrors it. Diners only: partners cannot change phone.
 */
export function PhoneBlock() {
  const router = useRouter()
  const queryClient = useQueryClient()
  const fromSignup = useSearchParams().get(SIGNUP_PARAM) === '1'
  const [skipped, setSkipped] = useState(false)
  const { user: stored, setAuth } = useAuthStore()
  const { data: me } = useQuery<User>({
    queryKey: ME_PHONE_KEY,
    queryFn: () => api.get('/auth/me').then((r) => r.data),
    enabled: stored?.role === 'diner',
  })
  useEffect(() => {
    if (me) setAuth(me)
  }, [me, setAuth])

  if (!me || me.role !== 'diner') return null

  const offer = fromSignup && !skipped && !!me.phone && !me.phone_verified
  return (
    <PhoneVerification
      key={offer ? 'offer' : 'idle'}
      user={me}
      startInCodeStep={offer}
      onDone={
        offer
          ? () => {
              setSkipped(true)
              router.replace('/my-bookings')
            }
          : undefined
      }
      onUserChange={(updated) => queryClient.setQueryData(ME_PHONE_KEY, updated)}
    />
  )
}
