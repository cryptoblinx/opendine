'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useForm } from 'react-hook-form'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { toast } from '@/hooks/use-toast'

type UserRole = 'restaurant_admin' | 'diner' | 'platform_admin'

interface FormData {
  email: string
  full_name: string
  phone: string
  password: string
  role: UserRole
}

export default function CreateUserPage() {
  const router = useRouter()
  const tAdmin = useTranslations('admin')
  const tCommon = useTranslations('common')
  const [error, setError] = useState('')
  const { register, handleSubmit, formState: { isSubmitting } } = useForm<FormData>({
    defaultValues: { role: 'restaurant_admin' },
  })

  async function onSubmit(data: FormData) {
    try {
      setError('')
      await api.post('/admin/users', data)
      toast({ title: tAdmin('userCreated') })
      router.push('/admin/users')
    } catch (e) {
      setError(getErrorMessage(e))
    }
  }

  return (
    <div className="max-w-lg space-y-6">
      <div>
        <Link href="/admin/users" className="text-sm text-muted-foreground hover:text-foreground">{tAdmin('backToUsers')}</Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{tAdmin('createUserTitle')}</h1>
        <p className="text-muted-foreground">{tAdmin('createUserSubtitle')}</p>
      </div>

      <Card>
        <CardHeader><CardTitle>{tAdmin('userDataTitle')}</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="full_name">{tAdmin('fullNameLabel')}</Label>
              <Input id="full_name" {...register('full_name', { required: true })} placeholder={tAdmin('fullNamePlaceholder')} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="email">{tAdmin('colEmail')}</Label>
              <Input id="email" type="email" {...register('email', { required: true })} placeholder="name@example.com" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="phone">{tAdmin('colPhone')}</Label>
              <Input id="phone" {...register('phone')} placeholder="+34 612 345 678" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">{tAdmin('initialPassword')}</Label>
              <Input id="password" type="password" {...register('password', { required: true, minLength: 8 })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="role">{tAdmin('colRole')}</Label>
              <select
                id="role"
                {...register('role')}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="restaurant_admin">{tAdmin('roleLabel_restaurant_admin')}</option>
                <option value="diner">{tAdmin('roleLabel_diner')}</option>
                <option value="platform_admin">{tAdmin('roleLabel_platform_admin')}</option>
              </select>
            </div>
            {error && <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
            <div className="flex gap-3 pt-2">
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? tAdmin('creatingUser') : tAdmin('createUser')}
              </Button>
              <Button type="button" variant="outline" onClick={() => router.push('/admin/users')}>
                {tCommon('cancel')}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
