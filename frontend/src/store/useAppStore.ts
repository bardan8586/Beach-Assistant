/**
 * Application Store
 * =================
 * Zustand state management for global app state
 */

import { create } from 'zustand'
import type { Swimmer } from '../types/swimmer'
import type { Alert } from '../types/alert'
import type { Camera } from '../types/camera'

interface AppState {
  // Camera
  selectedCamera: string
  cameras: Camera[]
  setSelectedCamera: (cameraId: string) => void
  setCameras: (cameras: Camera[]) => void

  // Swimmers
  swimmers: Swimmer[]
  setSwimmers: (swimmers: Swimmer[]) => void
  updateSwimmers: (swimmers: Swimmer[]) => void

  // Alerts
  alerts: Alert[]
  setAlerts: (alerts: Alert[]) => void
  addAlert: (alert: Alert) => void
  acknowledgeAlert: (alertId: string) => void

  // UI State
  showBoundingBoxes: boolean
  showHeatmap: boolean
  showZones: boolean
  toggleBoundingBoxes: () => void
  toggleHeatmap: () => void
  toggleZones: () => void

  // Connection Status
  isConnected: boolean
  setIsConnected: (connected: boolean) => void
}

export const useAppStore = create<AppState>((set) => ({
  // Initial state
  selectedCamera: 'cam_001',
  cameras: [],
  swimmers: [],
  alerts: [],
  showBoundingBoxes: true,
  showHeatmap: false,
  showZones: true,  // Show water zones by default
  isConnected: false,

  // Camera actions
  setSelectedCamera: (cameraId) => set({ selectedCamera: cameraId }),
  setCameras: (cameras) => set({ cameras }),

  // Swimmer actions
  setSwimmers: (swimmers) => set({ swimmers }),
  updateSwimmers: (newSwimmers) =>
    set((state) => ({
      swimmers: mergeSwimmers(state.swimmers, newSwimmers),
    })),

  // Alert actions
  setAlerts: (alerts) => set({ alerts }),
  addAlert: (alert) =>
    set((state) => ({
      alerts: [alert, ...state.alerts],
    })),
  acknowledgeAlert: (alertId) =>
    set((state) => ({
      alerts: state.alerts.map((a) =>
        a.alert_id === alertId
          ? { ...a, status: 'acknowledged' as const, acknowledged_at: new Date().toISOString() }
          : a
      ),
    })),

  // UI actions
  toggleBoundingBoxes: () =>
    set((state) => ({ showBoundingBoxes: !state.showBoundingBoxes })),
  toggleHeatmap: () =>
    set((state) => ({ showHeatmap: !state.showHeatmap })),
  toggleZones: () =>
    set((state) => ({ showZones: !state.showZones })),

  // Connection actions
  setIsConnected: (isConnected) => set({ isConnected }),
}))

/**
 * Merge swimmers by track_id, keeping the most recent payload per track and
 * dropping any track that hasn't been re-observed in the last STALE_MS.
 *
 * Without this, every track_id the pipeline ever assigned accumulates forever
 * (e.g. "Active swimmers (107)" on a clip that only ever has 8 people on screen).
 * The operator board needs current-frame semantics with a small grace window so
 * a one-frame miss doesn't blink rows out.
 */
const STALE_MS = 3000

function mergeSwimmers(existing: Swimmer[], incoming: Swimmer[]): Swimmer[] {
  const now = Date.now()
  const merged = new Map<number, Swimmer>()

  // Carry over existing entries only if they're still fresh.
  existing.forEach((s) => {
    const seen = s.last_seen ? Date.parse(s.last_seen) : 0
    if (Number.isFinite(seen) && now - seen <= STALE_MS) {
      merged.set(s.track_id, s)
    }
  })

  // Incoming detections always win (and stamp `last_seen` upstream in App.tsx).
  incoming.forEach((s) => merged.set(s.track_id, s))

  return Array.from(merged.values())
}


