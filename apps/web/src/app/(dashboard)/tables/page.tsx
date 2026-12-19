'use client'

import { useState, type DragEvent } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { useTranslations } from 'next-intl'
import { api, getErrorMessage } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog'
import type { Table, TableCreateRequest } from '@opendine/types'
import { toast } from '@/hooks/use-toast'
import { Plus, Archive, Users, Pencil, List, Map } from 'lucide-react'

const ZONES = ['indoor', 'outdoor', 'terrace', 'bar', 'private', 'other'] as const
type Zone = (typeof ZONES)[number]
type TablesViewMode = 'list' | 'floor'

const FLOOR_DEFAULT_POSITIONS = [
  { x: 14, y: 18 },
  { x: 36, y: 18 },
  { x: 58, y: 18 },
  { x: 80, y: 18 },
  { x: 14, y: 44 },
  { x: 36, y: 44 },
  { x: 58, y: 44 },
  { x: 80, y: 44 },
  { x: 14, y: 70 },
  { x: 36, y: 70 },
  { x: 58, y: 70 },
  { x: 80, y: 70 },
]

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function getFallbackFloorPosition(index: number) {
  return FLOOR_DEFAULT_POSITIONS[index % FLOOR_DEFAULT_POSITIONS.length]
}

function TableCard({
  table,
  onDeactivate,
  onRestore,
  onEdit,
}: {
  table: Table
  onDeactivate: (id: string) => void
  onRestore: (id: string) => void
  onEdit: (table: Table) => void
}) {
  const t = useTranslations('tables')
  const tCommon = useTranslations('common')

  const zoneLabels: Record<Zone, string> = {
    indoor: t('zoneIndoor'),
    outdoor: t('zoneOutdoor'),
    terrace: t('zoneTerrace'),
    bar: t('zoneBar'),
    private: t('zonePrivate'),
    other: t('zoneOther'),
  }

  return (
    <div
      className={`relative rounded-xl border p-4 transition-opacity ${
        table.is_active ? '' : 'opacity-40'
      }`}
    >
      {/* Status dot */}
      <span
        className={`absolute top-3 end-3 h-2 w-2 rounded-full ${
          table.is_active ? 'bg-emerald-500' : 'bg-gray-300'
        }`}
      />

      <div className="space-y-3">
        <div>
          <p className="text-lg font-bold tracking-tight">{table.name}</p>
          <p className="text-xs text-muted-foreground mt-0.5 capitalize">
            {table.zone ? zoneLabels[table.zone as Zone] : t('noZone')}
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <Users className="h-3.5 w-3.5" />
          <span>
            {table.min_capacity === table.max_capacity
              ? `${table.min_capacity} ${t('persons')}`
              : `${table.min_capacity}–${table.max_capacity} ${t('persons')}`}
          </span>
        </div>
        <button
          onClick={() => onEdit(table)}
          className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          <Pencil className="h-3.5 w-3.5" />
          {tCommon('edit')}
        </button>
        {table.is_active ? (
          <button
            onClick={() => onDeactivate(table.id)}
            className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-destructive transition-colors"
          >
            <Archive className="h-3.5 w-3.5" />
            {t('archive')}
          </button>
        ) : (
          <button
            onClick={() => onRestore(table.id)}
            className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-emerald-700 transition-colors"
          >
            <Archive className="h-3.5 w-3.5" />
            {t('restore')}
          </button>
        )}
      </div>
    </div>
  )
}

export default function TablesPage() {
  const { user } = useAuthStore()
  const qc = useQueryClient()
  const t = useTranslations('tables')
  const tCommon = useTranslations('common')

  const [createOpen, setCreateOpen] = useState(false)
  const [editingTable, setEditingTable] = useState<Table | null>(null)
  const [viewMode, setViewMode] = useState<TablesViewMode>('list')
  const [draggingTableId, setDraggingTableId] = useState<string | null>(null)

  const { data: restaurants } = useQuery({
    queryKey: ['my-restaurants', 'reservations'],
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'reservations' } })
        .then((r) => r.data),
    enabled: !!user,
  })
  const restaurantId: string | undefined = restaurants?.[0]?.id
  const hasRestaurant = !!restaurantId

  const { data: tables = [], isLoading } = useQuery<Table[]>({
    queryKey: ['tables', restaurantId],
    queryFn: () =>
      api
        .get(`/restaurants/${restaurantId}/tables`, { params: { active_only: false } })
        .then((r) => r.data),
    enabled: !!restaurantId,
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { isSubmitting },
  } = useForm<TableCreateRequest>()
  const {
    register: registerEdit,
    handleSubmit: handleSubmitEdit,
    reset: resetEdit,
    formState: { isSubmitting: isEditSubmitting },
  } = useForm<TableCreateRequest>()

  // Build zone labels inside component (needed for toast messages and tabs)
  const zoneLabels: Record<Zone, string> = {
    indoor: t('zoneIndoor'),
    outdoor: t('zoneOutdoor'),
    terrace: t('zoneTerrace'),
    bar: t('zoneBar'),
    private: t('zonePrivate'),
    other: t('zoneOther'),
  }

  const createMutation = useMutation({
    mutationFn: (data: TableCreateRequest) => {
      if (!restaurantId) {
        throw new Error('No restaurant assigned')
      }
      return api.post(`/restaurants/${restaurantId}/tables`, {
        ...data,
        min_capacity: Number(data.min_capacity),
        max_capacity: Number(data.max_capacity),
        zone: data.zone || undefined,
      })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tables'] })
      toast({ title: t('tableCreated') })
      setCreateOpen(false)
      reset()
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })

  const deactivateMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/tables/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tables'] })
      toast({ title: t('tableArchivedMsg') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })
  const restoreMutation = useMutation({
    mutationFn: (id: string) => api.post(`/tables/${id}/restore`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tables'] })
      toast({ title: t('tableRestoredMsg') })
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })
  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: TableCreateRequest }) =>
      api.patch(`/tables/${id}`, {
        ...data,
        min_capacity: Number(data.min_capacity),
        max_capacity: Number(data.max_capacity),
        zone: data.zone || undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tables'] })
      toast({ title: t('tableUpdated') })
      setEditingTable(null)
    },
    onError: (e) => toast({ title: getErrorMessage(e), variant: 'destructive' }),
  })
  const positionMutation = useMutation({
    mutationFn: ({ id, pos_x, pos_y }: { id: string; pos_x: number; pos_y: number }) =>
      api.patch(`/tables/${id}`, { pos_x, pos_y }),
    onMutate: async ({ id, pos_x, pos_y }) => {
      if (!restaurantId) return { previous: undefined as Table[] | undefined }
      const queryKey = ['tables', restaurantId] as const
      await qc.cancelQueries({ queryKey })
      const previous = qc.getQueryData<Table[]>(queryKey)
      if (previous) {
        qc.setQueryData<Table[]>(
          queryKey,
          previous.map((table) => (table.id === id ? { ...table, pos_x, pos_y } : table))
        )
      }
      return { previous }
    },
    onError: (e, _, ctx) => {
      if (restaurantId && ctx?.previous) {
        qc.setQueryData(['tables', restaurantId], ctx.previous)
      }
      toast({ title: getErrorMessage(e), variant: 'destructive' })
    },
    onSuccess: () => {
      toast({ title: t('tableMoved') })
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ['tables'] })
    },
  })

  function openEdit(table: Table) {
    setEditingTable(table)
    resetEdit({
      name: table.name,
      min_capacity: table.min_capacity,
      max_capacity: table.max_capacity,
      zone: table.zone,
      is_combinable: table.is_combinable,
    })
  }

  const activeTables = tables.filter((tbl) => tbl.is_active)
  const grouped = tables.reduce<Record<string, Table[]>>((acc, tbl) => {
    const z = tbl.zone && tbl.zone.trim().length ? tbl.zone : '__none__'
    ;(acc[z] ??= []).push(tbl)
    return acc
  }, {})
  const usedZones = ZONES.filter((z) => grouped[z]?.length)
  const unzonedTables = grouped.__none__ ?? []
  const floorZones: Array<Zone | '__none__'> = [
    ...usedZones,
    ...(unzonedTables.length ? (['__none__'] as const) : []),
  ]

  function getTableZoneValue(table: Table): Zone | '__none__' {
    return table.zone && table.zone.trim().length ? (table.zone as Zone) : '__none__'
  }

  function getTableCoordinates(table: Table, index: number) {
    if (typeof table.pos_x === 'number' && typeof table.pos_y === 'number') {
      return { x: table.pos_x, y: table.pos_y }
    }
    return getFallbackFloorPosition(index)
  }

  function handleDragStart(
    event: DragEvent<HTMLButtonElement>,
    tableId: string
  ) {
    event.dataTransfer.setData('opendine-table-id', tableId)
    event.dataTransfer.effectAllowed = 'move'
    setDraggingTableId(tableId)
  }

  function handleDropOnZone(
    event: DragEvent<HTMLDivElement>,
    zone: Zone | '__none__'
  ) {
    event.preventDefault()
    const tableId = event.dataTransfer.getData('opendine-table-id') || draggingTableId
    if (!tableId || !restaurantId) {
      setDraggingTableId(null)
      return
    }

    const draggedTable = tables.find((table) => table.id === tableId)
    if (!draggedTable || !draggedTable.is_active) {
      setDraggingTableId(null)
      return
    }

    const tableZone = getTableZoneValue(draggedTable)
    if (tableZone !== zone) {
      toast({
        title: t('zoneMoveError'),
        description: t('zoneMoveDesc'),
        variant: 'destructive',
      })
      setDraggingTableId(null)
      return
    }

    const rect = event.currentTarget.getBoundingClientRect()
    const x = clamp(((event.clientX - rect.left) / rect.width) * 100, 6, 94)
    const y = clamp(((event.clientY - rect.top) / rect.height) * 100, 8, 92)

    positionMutation.mutate({
      id: tableId,
      pos_x: Number(x.toFixed(2)),
      pos_y: Number(y.toFixed(2)),
    })
    setDraggingTableId(null)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('title')}</h1>
          <p className="text-muted-foreground">
            {isLoading ? (
              <Skeleton className="h-4 w-40 inline-block" />
            ) : (
              t('activeCount', { count: activeTables.length })
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-md border p-1">
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs ${
                viewMode === 'list' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
              }`}
            >
              <List className="h-3.5 w-3.5" />
              {t('list')}
            </button>
            <button
              type="button"
              onClick={() => setViewMode('floor')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs ${
                viewMode === 'floor' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
              }`}
            >
              <Map className="h-3.5 w-3.5" />
              {t('floor')}
            </button>
          </div>
          <Button onClick={() => setCreateOpen(true)} disabled={!hasRestaurant}>
            <Plus className="h-4 w-4 me-1.5" />
            {t('add')}
          </Button>
        </div>
      </div>

      {!hasRestaurant && (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {t('noRestaurant')}
          </CardContent>
        </Card>
      )}

      {/* Content */}
      {isLoading ? (
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="h-32 rounded-xl" />
          ))}
        </div>
      ) : tables.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Users className="h-8 w-8 text-muted-foreground/30 mx-auto mb-3" />
            <p className="text-sm text-muted-foreground">
              {t('noTables')}
            </p>
          </CardContent>
        </Card>
      ) : viewMode === 'floor' ? (
        <Card>
          <CardContent className="pt-6">
            <div className="mb-4 rounded-lg border border-stone-200 bg-stone-50 p-3 text-xs text-stone-600">
              {t('floorHint')}
            </div>
            <div className="space-y-5">
              {floorZones.map((zone) => {
                const zoneTables = grouped[zone] ?? []
                const zoneLabel = zone === '__none__' ? t('noZone') : zoneLabels[zone]
                return (
                  <section key={zone} className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h2 className="text-sm font-semibold">{zoneLabel}</h2>
                      <span className="text-xs text-muted-foreground">
                        {t('tableCount', { count: zoneTables.length })}
                      </span>
                    </div>
                    <div
                      className="relative h-[420px] overflow-hidden rounded-xl border border-dashed border-stone-300 bg-stone-50"
                      onDragOver={(event) => event.preventDefault()}
                      onDrop={(event) => handleDropOnZone(event, zone)}
                    >
                      {zoneTables.map((table, index) => {
                        const coords = getTableCoordinates(table, index)
                        return (
                          <button
                            key={table.id}
                            type="button"
                            draggable={table.is_active}
                            onDragStart={(event) => handleDragStart(event, table.id)}
                            onDragEnd={() => setDraggingTableId(null)}
                            onDoubleClick={() => openEdit(table)}
                            className={`absolute w-24 -translate-x-1/2 -translate-y-1/2 rounded-lg border px-2 py-2 text-start shadow-sm transition ${
                              table.is_active
                                ? 'cursor-move border-stone-200 bg-white hover:border-orange-300'
                                : 'cursor-not-allowed border-stone-100 bg-stone-100 opacity-60'
                            } ${
                              draggingTableId === table.id ? 'opacity-50' : ''
                            }`}
                            style={{ left: `${coords.x}%`, top: `${coords.y}%` }}
                          >
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-semibold">{table.name}</span>
                              <span
                                className={`h-2 w-2 rounded-full ${
                                  table.is_active ? 'bg-emerald-500' : 'bg-stone-300'
                                }`}
                              />
                            </div>
                            <p className="mt-1 text-[10px] text-muted-foreground">
                              {table.min_capacity === table.max_capacity
                                ? `${table.min_capacity} pers.`
                                : `${table.min_capacity}-${table.max_capacity} pers.`}
                            </p>
                            <p className="mt-1 text-[10px] text-muted-foreground">
                              {table.is_active ? t('dragToMove') : t('archivedLabel')}
                            </p>
                          </button>
                        )
                      })}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-7 px-2 text-xs"
                        onClick={() => {
                          const target = zoneTables.find((table) => table.is_active)
                          if (target) openEdit(target)
                        }}
                        disabled={!zoneTables.some((table) => table.is_active)}
                      >
                        {t('editTableBtn')}
                      </Button>
                      <p className="self-center text-xs text-muted-foreground">
                        {t('doubleClickHint')}
                      </p>
                    </div>
                  </section>
                )
              })}
            </div>
          </CardContent>
        </Card>
      ) : usedZones.length === 1 ? (
        // Single zone — no tabs
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {tables.map((tbl) => (
            <TableCard
              key={tbl.id}
              table={tbl}
              onEdit={openEdit}
              onDeactivate={(id) => deactivateMutation.mutate(id)}
              onRestore={(id) => restoreMutation.mutate(id)}
            />
          ))}
        </div>
      ) : (
        <Tabs defaultValue="all">
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="all">
              {t('tabAll', { count: tables.length })}
            </TabsTrigger>
            {usedZones.map((z) => (
              <TabsTrigger key={z} value={z}>
                {zoneLabels[z]} ({grouped[z].length})
              </TabsTrigger>
            ))}
            {unzonedTables.length > 0 && (
              <TabsTrigger value="__none__">
                {t('tabNoZone', { count: unzonedTables.length })}
              </TabsTrigger>
            )}
          </TabsList>

          <TabsContent value="all">
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {tables.map((tbl) => (
                <TableCard
                  key={tbl.id}
                  table={tbl}
                  onEdit={openEdit}
                  onDeactivate={(id) => deactivateMutation.mutate(id)}
                  onRestore={(id) => restoreMutation.mutate(id)}
                />
              ))}
            </div>
          </TabsContent>

          {usedZones.map((z) => (
            <TabsContent key={z} value={z}>
              <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {grouped[z].map((tbl) => (
                  <TableCard
                    key={tbl.id}
                    table={tbl}
                    onEdit={openEdit}
                    onDeactivate={(id) => deactivateMutation.mutate(id)}
                    onRestore={(id) => restoreMutation.mutate(id)}
                  />
                ))}
              </div>
            </TabsContent>
          ))}
          {unzonedTables.length > 0 && (
            <TabsContent value="__none__">
              <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {unzonedTables.map((tbl) => (
                  <TableCard
                    key={tbl.id}
                    table={tbl}
                    onEdit={openEdit}
                    onDeactivate={(id) => deactivateMutation.mutate(id)}
                    onRestore={(id) => restoreMutation.mutate(id)}
                  />
                ))}
              </div>
            </TabsContent>
          )}
        </Tabs>
      )}

      {/* Create modal */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t('newTable')}</DialogTitle>
          </DialogHeader>
          <form
            onSubmit={handleSubmit((d) => createMutation.mutate(d))}
            className="space-y-4 mt-2"
          >
            <div className="space-y-1.5">
              <Label>{t('nameNumber')}</Label>
              <Input
                {...register('name', { required: true })}
                placeholder={t('namePlaceholder')}
                autoFocus
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label>{t('minPersons')}</Label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  {...register('min_capacity', { required: true })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>{t('maxPersons')}</Label>
                <Input
                  type="number"
                  min={1}
                  max={30}
                  {...register('max_capacity', { required: true })}
                />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label>{t('zone')}</Label>
              <select
                {...register('zone')}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="">{t('noZone')}</option>
                {ZONES.map((z) => (
                  <option key={z} value={z}>
                    {zoneLabels[z]}
                  </option>
                ))}
              </select>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => { setCreateOpen(false); reset() }}
              >
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={isSubmitting || createMutation.isPending}>
                {createMutation.isPending ? t('creating') : tCommon('create')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Edit modal */}
      <Dialog
        open={!!editingTable}
        onOpenChange={(open) => {
          if (!open) {
            setEditingTable(null)
            resetEdit()
          }
        }}
      >
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t('editTable')}</DialogTitle>
          </DialogHeader>
          <form
            onSubmit={handleSubmitEdit((d) => {
              if (!editingTable) return
              updateMutation.mutate({ id: editingTable.id, data: d })
            })}
            className="space-y-4 mt-2"
          >
            <div className="space-y-1.5">
              <Label>{t('nameNumber')}</Label>
              <Input
                {...registerEdit('name', { required: true })}
                placeholder={t('namePlaceholder')}
                autoFocus
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label>{t('minPersons')}</Label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  {...registerEdit('min_capacity', { required: true })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>{t('maxPersons')}</Label>
                <Input
                  type="number"
                  min={1}
                  max={30}
                  {...registerEdit('max_capacity', { required: true })}
                />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label>{t('zone')}</Label>
              <select
                {...registerEdit('zone')}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="">{t('noZone')}</option>
                {ZONES.map((z) => (
                  <option key={z} value={z}>
                    {zoneLabels[z]}
                  </option>
                ))}
              </select>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setEditingTable(null)
                  resetEdit()
                }}
              >
                {tCommon('cancel')}
              </Button>
              <Button type="submit" disabled={isEditSubmitting || updateMutation.isPending}>
                {updateMutation.isPending ? tCommon('saving') : t('saveChanges')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
