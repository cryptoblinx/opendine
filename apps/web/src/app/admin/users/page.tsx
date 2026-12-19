'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import Link from 'next/link'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { toast } from '@/hooks/use-toast'
import { Plus } from 'lucide-react'

type UserRole = 'diner' | 'restaurant_admin' | 'platform_admin'
type RoleFilter = 'all' | UserRole

interface AdminUser {
  id: string
  email: string
  full_name: string
  phone: string | null
  role: UserRole
  is_active: boolean
  created_at: string
}

const ROLE_COLORS: Record<UserRole, string> = {
  diner: 'bg-slate-100 text-slate-700',
  restaurant_admin: 'bg-blue-100 text-blue-700',
  platform_admin: 'bg-amber-100 text-amber-700',
}

export default function AdminUsersPage() {
  const qc = useQueryClient()
  const tAdmin = useTranslations('admin')
  const tCommon = useTranslations('common')
  const { user: me } = useAuthStore()

  const ROLE_LABELS: Record<UserRole, string> = {
    diner: tAdmin('roleLabel_diner'),
    restaurant_admin: tAdmin('roleLabel_restaurant_admin'),
    platform_admin: tAdmin('roleLabel_platform_admin'),
  }
  const FILTER_TABS: { key: RoleFilter; label: string }[] = [
    { key: 'all', label: tAdmin('filter_all') },
    { key: 'restaurant_admin', label: tAdmin('filter_restaurant_admin') },
    { key: 'diner', label: tAdmin('filter_diner') },
    { key: 'platform_admin', label: tAdmin('filter_platform_admin') },
  ]
  const [filter, setFilter] = useState<RoleFilter>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [confirm, setConfirm] = useState<{ userId: string; userName: string; newRole: UserRole } | null>(null)

  const { data: usersData, isLoading } = useQuery({
    queryKey: ['admin-users', filter],
    queryFn: () =>
      api.get('/admin/users', {
        params: { ...(filter !== 'all' ? { role: filter } : {}), size: 100 },
      }).then((r) => r.data),
  })

  const users: AdminUser[] = usersData?.items ?? []

  const roleMutation = useMutation({
    mutationFn: ({ id, role }: { id: string; role: UserRole }) =>
      api.patch(`/admin/users/${id}/role`, { role }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin-users'] })
      qc.invalidateQueries({ queryKey: ['admin-metrics'] })
      setExpandedId(null)
      setConfirm(null)
      toast({ title: tAdmin('roleUpdated') })
    },
    onError: (e) => {
      setConfirm(null)
      toast({ title: getErrorMessage(e), variant: 'destructive' })
    },
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{tAdmin('usersTitle')}</h1>
          <p className="text-muted-foreground">{tAdmin('usersSubtitle')}</p>
        </div>
        <Button asChild>
          <Link href="/admin/users/create">
            <Plus className="me-2 h-4 w-4" /> {tAdmin('createUser')}
          </Link>
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>
            {tAdmin('userCount', { count: usersData?.total ?? 0 })}
          </CardTitle>
          <div className="flex gap-1 rounded-lg bg-muted p-1 w-fit mt-2">
            {FILTER_TABS.map(({ key, label }) => (
              <button
                key={key}
                onClick={() => setFilter(key)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                  filter === key
                    ? 'bg-background text-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">{tAdmin('loading')}</p>
          ) : users.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">{tAdmin('noUsers')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-start">
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colName')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colEmail')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colPhone')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colRole')}</th>
                    <th className="pb-3 pe-4 font-medium text-muted-foreground">{tAdmin('colUserStatus')}</th>
                    <th className="pb-3 font-medium text-muted-foreground text-end">{tAdmin('colChangeRole')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {users.map((u) => (
                    <tr key={u.id} className="hover:bg-muted/30 transition-colors">
                      <td className="py-3 pe-4 font-medium">{u.full_name}</td>
                      <td className="py-3 pe-4 text-muted-foreground">{u.email}</td>
                      <td className="py-3 pe-4 text-muted-foreground">{u.phone ?? '—'}</td>
                      <td className="py-3 pe-4">
                        <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${ROLE_COLORS[u.role as UserRole] ?? 'bg-slate-100 text-slate-700'}`}>
                          {ROLE_LABELS[u.role as UserRole] ?? u.role}
                        </span>
                      </td>
                      <td className="py-3 pe-4">
                        <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${u.is_active ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                          {u.is_active ? tAdmin('statusActive') : tAdmin('statusInactive')}
                        </span>
                      </td>
                      <td className="py-3 text-end">
                        {u.id === me?.id ? (
                          <span className="text-xs text-muted-foreground italic">{tAdmin('youLabel')}</span>
                        ) : expandedId === u.id ? (
                          <div className="flex items-center justify-end gap-1">
                            {(['diner', 'restaurant_admin', 'platform_admin'] as UserRole[])
                              .filter((r) => r !== u.role)
                              .map((role) => (
                                <Button
                                  key={role}
                                  size="sm"
                                  variant="outline"
                                  className="h-7 text-xs"
                                  onClick={() => setConfirm({ userId: u.id, userName: u.full_name, newRole: role })}
                                >
                                  → {ROLE_LABELS[role]}
                                </Button>
                              ))}
                            <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setExpandedId(null)}>
                              {tCommon('cancel')}
                            </Button>
                          </div>
                        ) : (
                          <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setExpandedId(u.id)}>
                            {tAdmin('changeLabel')}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <AlertDialog open={!!confirm} onOpenChange={(open) => { if (!open) setConfirm(null) }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{tAdmin('confirmRoleChangeTitle')}</AlertDialogTitle>
            <AlertDialogDescription>
              {tAdmin('confirmRoleChangeDesc').replace('?', '')} <strong>{confirm?.userName}</strong> →{' '}
              <strong>{confirm ? ROLE_LABELS[confirm.newRole] : ''}</strong>?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{tCommon('cancel')}</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => confirm && roleMutation.mutate({ id: confirm.userId, role: confirm.newRole })}
              disabled={roleMutation.isPending}
            >
              {tCommon('confirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
