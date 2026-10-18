import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { api, getActiveTenant, setActiveTenant } from '../api'
import type { Meta, Overview, Tenant } from '../types'

type Toast = { id: number; message: string; tone: 'info' | 'error' | 'success' }

type AppContextValue = {
  meta: Meta | null
  tenants: Tenant[]
  tenant: Tenant | null
  overview: Overview | null
  loading: boolean
  refreshKey: number
  switchTenant: (tenantId: string) => Promise<void>
  refresh: () => Promise<void>
  bumpRefresh: () => void
  toast: (message: string, tone?: Toast['tone']) => void
  toasts: Toast[]
  dismissToast: (id: number) => void
}

const AppContext = createContext<AppContextValue | null>(null)

export function AppProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [tenants, setTenants] = useState<Tenant[]>([])
  const [tenantId, setTenantId] = useState(getActiveTenant())
  const [overview, setOverview] = useState<Overview | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)
  const [toasts, setToasts] = useState<Toast[]>([])

  const toast = useCallback((message: string, tone: Toast['tone'] = 'info') => {
    const id = Date.now() + Math.random()
    setToasts((current) => [...current, { id, message, tone }])
    window.setTimeout(() => {
      setToasts((current) => current.filter((item) => item.id !== id))
    }, 3600)
  }, [])

  const dismissToast = useCallback((id: number) => {
    setToasts((current) => current.filter((item) => item.id !== id))
  }, [])

  const loadOverview = useCallback(async () => {
    try {
      setOverview(await api.overview())
    } catch (error) {
      toast(error instanceof Error ? error.message : '加载写作空间失败', 'error')
    }
  }, [toast])

  const refresh = useCallback(async () => {
    await loadOverview()
    setRefreshKey((value) => value + 1)
  }, [loadOverview])

  const bumpRefresh = useCallback(() => setRefreshKey((value) => value + 1), [])

  useEffect(() => {
    let cancelled = false
    async function boot() {
      try {
        const [metaPayload, tenantPayload] = await Promise.all([api.meta(), api.tenants()])
        if (cancelled) return
        setMeta(metaPayload)
        setTenants(tenantPayload.tenants)
        if (!tenantPayload.tenants.some((item) => item.id === tenantId)) {
          const fallback = tenantPayload.tenants[0]?.id || 'beichen'
          setActiveTenant(fallback)
          setTenantId(fallback)
        }
      } catch (error) {
        if (!cancelled) {
          toast(error instanceof Error ? error.message : '无法连接后端服务', 'error')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void boot()
    return () => {
      cancelled = true
    }
  }, [toast, tenantId])

  useEffect(() => {
    if (!tenants.length) return
    void loadOverview()
  }, [tenantId, tenants.length, loadOverview])

  const switchTenant = useCallback(
    async (nextId: string) => {
      if (nextId === tenantId) return
      setActiveTenant(nextId)
      setTenantId(nextId)
      setOverview(null)
      setLoading(true)
      try {
        await loadOverview()
      } finally {
        setLoading(false)
      }
      setRefreshKey((value) => value + 1)
    },
    [tenantId, loadOverview],
  )

  const tenant = useMemo(
    () => tenants.find((item) => item.id === tenantId) || null,
    [tenants, tenantId],
  )

  const value = useMemo<AppContextValue>(
    () => ({
      meta,
      tenants,
      tenant,
      overview,
      loading,
      refreshKey,
      switchTenant,
      refresh,
      bumpRefresh,
      toast,
      toasts,
      dismissToast,
    }),
    [
      meta,
      tenants,
      tenant,
      overview,
      loading,
      refreshKey,
      switchTenant,
      refresh,
      bumpRefresh,
      toast,
      toasts,
      dismissToast,
    ],
  )

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) throw new Error('useApp must be used inside AppProvider')
  return context
}
