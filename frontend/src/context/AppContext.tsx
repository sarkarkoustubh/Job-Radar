import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../api/client'
import type { HealthStatus, MatchMode, Profile } from '../types/api'

interface AppContextValue {
  health: HealthStatus | null
  profiles: Profile[]
  activeProfile: Profile | null
  activeProfileId: number | null
  matchMode: MatchMode
  loading: boolean
  backendOffline: boolean
  setActiveProfileId: (id: number) => void
  setMatchMode: (mode: MatchMode) => void
  refreshProfiles: () => Promise<Profile[]>
  refreshHealth: () => Promise<void>
}

const AppContext = createContext<AppContextValue | undefined>(undefined)

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [activeProfileId, setActiveProfileIdState] = useState<number | null>(() => {
    const saved = localStorage.getItem('job_radar_profile_id')
    return saved ? Number(saved) : null
  })
  const [matchMode, setMatchModeState] = useState<MatchMode>(() => {
    const saved = localStorage.getItem('job_radar_match_mode') as MatchMode | null
    if (saved === 'cv_only' || saved === 'manual_only' || saved === 'hybrid') return saved
    return 'hybrid'
  })
  const [loading, setLoading] = useState(true)
  const [backendOffline, setBackendOffline] = useState(false)

  const refreshHealth = useCallback(async () => {
    try {
      const h = await api.getHealth()
      setHealth(h)
      setBackendOffline(false)
    } catch {
      setBackendOffline(true)
    }
  }, [])

  const refreshProfiles = useCallback(async () => {
    try {
      const list = await api.getProfiles()
      setProfiles(list)
      setBackendOffline(false)
      setActiveProfileIdState((prev) => {
        if (prev && list.some((p) => p.id === prev)) return prev
        const def = list.find((p) => p.is_default) ?? list[0]
        if (def) {
          localStorage.setItem('job_radar_profile_id', String(def.id))
          return def.id
        }
        return null
      })
      return list
    } catch {
      setBackendOffline(true)
      return []
    }
  }, [])

  useEffect(() => {
    let mounted = true
    async function boot() {
      setLoading(true)
      await Promise.all([refreshHealth(), refreshProfiles()])
      if (mounted) setLoading(false)
    }
    boot()
    return () => {
      mounted = false
    }
  }, [refreshHealth, refreshProfiles])

  const setActiveProfileId = useCallback((id: number) => {
    setActiveProfileIdState(id)
    localStorage.setItem('job_radar_profile_id', String(id))
  }, [])

  const setMatchMode = useCallback((mode: MatchMode) => {
    setMatchModeState(mode)
    localStorage.setItem('job_radar_match_mode', mode)
  }, [])

  const activeProfile = profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null

  return (
    <AppContext.Provider
      value={{
        health,
        profiles,
        activeProfile,
        activeProfileId: activeProfile?.id ?? null,
        matchMode,
        loading,
        backendOffline,
        setActiveProfileId,
        setMatchMode,
        refreshProfiles,
        refreshHealth,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used inside AppProvider')
  return ctx
}
