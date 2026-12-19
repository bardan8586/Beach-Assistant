/**
 * Beach Assistant — operator dashboard.
 *
 * Layout principles:
 *  - Video + priority alerts above the fold (the two things a lifeguard needs first).
 *  - Swimmer board (sortable, risk-first) directly below the video.
 *  - Environment + stats + system health live in a secondary column / collapsible footer.
 *  - Dev affordances (debug panel, OpenCV checkbox) only render in DEV builds.
 *
 * Data flow:
 *  - WebSocket → frame_result → swimmers + alerts + frame buffer for replay.
 *  - REST fallback only used for initial swimmers list / playback hydration.
 *  - Health: real periodic /api/health check + WS state, surfaced in header + status card.
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import axios from 'axios'
import './index.css'

import Header from './components/Layout/Header'
import VideoCommandStrip from './components/VideoUpload/VideoCommandStrip'
import VideoUploader from './components/VideoUpload/VideoUploader'
import VideoPlayer from './components/VideoFeed/VideoPlayer'
import PriorityDashboard from './components/Lifeguard/PriorityDashboard'
import FocusMode from './components/Lifeguard/FocusMode'
import SwimmerList from './components/Swimmers/SwimmerList'
import DetailedStats from './components/Stats/DetailedStats'
import CoastalConditionsPanel from './components/Coastal/CoastalConditionsPanel'
import SectionHeader from './components/Layout/SectionHeader'
import DataDebugPanel from './components/Debug/DataDebugPanel'

import { useAppStore } from './store/useAppStore'
import { useWebSocket } from './hooks/useWebSocket'
import { apiService } from './services/api'
import { videoService } from './services/videoService'
import { playbackService } from './services/playbackService'
import { audioAlertService } from './services/audioAlertService'
import type { FrameResult, AlertData } from './types/frameResult'

const IS_DEV = import.meta.env?.DEV === true

function App() {
  // --- Upload / processing state ---
  const [uploadedVideo, setUploadedVideo] = useState<File | null>(null)
  const [videoUrl, setVideoUrl] = useState<string>('')
  const [videoId, setVideoId] = useState<string | null>(null)
  const [processing, setProcessing] = useState(false)
  const [processingStatus, setProcessingStatus] = useState<
    'idle' | 'uploading' | 'processing' | 'completed' | 'error'
  >('idle')
  const [uploadProgress, setUploadProgress] = useState(0)
  const [autoAnalyze, setAutoAnalyze] = useState(true)
  const [maxUploadBytes, setMaxUploadBytes] = useState<number | null>(null)
  const [openCvWindow, setOpenCvWindow] = useState(false)

  // --- Frame / playback ---
  const [frameResults, setFrameResults] = useState<FrameResult[]>([])
  const [playbackMode, setPlaybackMode] = useState(false)

  // --- Alerts (live + ack tracking) ---
  const [alerts, setAlerts] = useState<AlertData[]>([])
  const [audioEnabled, setAudioEnabled] = useState(true)

  // --- Focus mode ---
  const [focusedSwimmerId, setFocusedSwimmerId] = useState<number | null>(null)
  const videoElementRef = useRef<HTMLVideoElement | null>(null)
  const [riskHistory, setRiskHistory] = useState<Record<number, number[]>>({})

  // --- Errors & polling ---
  const [playbackError, setPlaybackError] = useState<string | null>(null)
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null)
  const statusPollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const {
    swimmers,
    showBoundingBoxes,
    showZones,
    selectedCamera,
    updateSwimmers,
    setIsConnected,
    toggleBoundingBoxes,
    toggleZones,
    setSelectedCamera,
  } = useAppStore()

  // -----------------------------------------------------------------
  // WebSocket — single source of truth for live frames + alerts
  // -----------------------------------------------------------------
  const { isConnected: wsConnected } = useWebSocket({
    cameraId: selectedCamera,
    onMessage: (message) => {
      const fr =
        (message as { type?: string; data?: FrameResult }).type === 'frame_result' &&
        (message as { data?: FrameResult }).data
          ? (message as { data: FrameResult }).data
          : (message as unknown as FrameResult)

      const ws =
        fr?.swimmers ?? (message as { swimmers?: FrameResult['swimmers'] }).swimmers
      const alertsList =
        fr?.alerts ?? (message as { alerts?: FrameResult['alerts'] }).alerts
      const isFrameResult =
        fr && typeof fr.frame_index === 'number' && typeof fr.video_width === 'number'

      if (!isFrameResult && !ws && !alertsList) return

      const cam = fr?.camera_id ?? (message as { camera_id?: string }).camera_id ?? selectedCamera

      // Alerts: merge in-place so an already-acknowledged alert never resurrects.
      if (alertsList && Array.isArray(alertsList)) {
        setAlerts((prev) => {
          const ackIds = new Set(prev.filter((a) => a.acknowledged).map((a) => a.alert_id))
          const merged = alertsList.map((a) => (ackIds.has(a.alert_id) ? { ...a, acknowledged: true } : a))
          return merged
        })
      }

      // Swimmers: update store with full risk/zone/behaviour so the board can sort.
      if (ws && Array.isArray(ws)) {
        const formatted = ws.map((s) => ({
          track_id: s.track_id,
          camera_id: cam,
          bbox: s.bbox || { x: 0, y: 0, w: 0, h: 0 },
          confidence: s.confidence ?? 0.8,
          risk_score: s.risk_score ?? 0,
          risk_level: s.risk_level ?? 'LOW',
          behavior: s.behavior ?? 'NORMAL',
          zone: s.zone ?? 'SAFE',
          time_in_water: s.time_in_water ?? 0,
          velocity: s.velocity ?? 0,
          first_seen: new Date().toISOString(),
          last_seen: new Date().toISOString(),
          status: 'active' as const,
        }))
        updateSwimmers(formatted)

        // Per-track risk history (capped) for FocusMode sparkline.
        setRiskHistory((prev) => {
          const next = { ...prev }
          for (const s of ws) {
            const arr = next[s.track_id] ?? []
            next[s.track_id] = [...arr.slice(-59), Math.round(s.risk_score ?? 0)]
          }
          return next
        })
      }

      // Frame buffer for overlay sync + playback.
      if (isFrameResult && fr) {
        const frame: FrameResult = {
          video_id: fr.video_id ?? 'realtime',
          camera_id: cam,
          frame_index: fr.frame_index,
          timestamp_ms: fr.timestamp_ms ?? 0,
          video_width: fr.video_width,
          video_height: fr.video_height,
          swimmers: fr.swimmers ?? [],
          scene: fr.scene,
          metrics: fr.metrics,
          alerts: fr.alerts ?? [],
          system_mode: fr.system_mode ?? 'live',
        }
        setFrameResults((prev) => {
          const idx = prev.findIndex((f) => f.frame_index === frame.frame_index)
          const next =
            idx >= 0
              ? prev.map((f, i) => (i === idx ? frame : f))
              : [...prev, frame].sort((a, b) => a.frame_index - b.frame_index)
          return next.length > 600 ? next.slice(-600) : next
        })
      }
    },
    autoConnect: true,
  })

  useEffect(() => {
    setIsConnected(wsConnected)
  }, [wsConnected, setIsConnected])

  // -----------------------------------------------------------------
  // Real backend health check — independent of WebSocket connectivity
  // -----------------------------------------------------------------
  useEffect(() => {
    let cancelled = false
    const ping = async () => {
      const ok = await apiService.healthCheck()
      if (!cancelled) setApiHealthy(ok)
    }
    ping()
    const id = setInterval(ping, 10_000)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [])

  // -----------------------------------------------------------------
  // Upload limits + initial REST hydration (kept light; WS is primary).
  // -----------------------------------------------------------------
  useEffect(() => {
    void apiService
      .getVideoUploadLimits()
      .then((lim) => setMaxUploadBytes(lim.max_upload_bytes))
      .catch(() => setMaxUploadBytes(50 * 1024 * 1024))
  }, [])

  useEffect(() => {
    const fetchSwimmers = async () => {
      try {
        const data = await apiService.getSwimmers(selectedCamera)
        if (data.length > 0) updateSwimmers(data)
      } catch {
        /* swallow — WebSocket is the live source of truth */
      }
    }
    fetchSwimmers()
    // Refresh fallback every 5s — only useful if WebSocket is down.
    const interval = setInterval(fetchSwimmers, 5000)
    return () => clearInterval(interval)
  }, [selectedCamera, updateSwimmers])

  // -----------------------------------------------------------------
  // Single audio pipeline: PriorityDashboard no longer speaks; App does.
  // -----------------------------------------------------------------
  useEffect(() => {
    if (!audioEnabled) return
    const urgent = alerts.filter(
      (a) => !a.acknowledged && (a.level === 'emergency' || a.level === 'alert'),
    )
    for (const a of urgent) {
      audioAlertService.speakAlert(a.swimmer_id, a.level, a.zone, a.action_recommended, a.alert_id)
    }
  }, [alerts, audioEnabled])

  // -----------------------------------------------------------------
  // Upload + processing
  // -----------------------------------------------------------------
  const handleVideoSelected = async (file: File) => {
    setPlaybackError(null)
    setUploadedVideo(file)
    setFrameResults([])
    setPlaybackMode(false)
    setUploadProgress(0)

    const url = URL.createObjectURL(file)
    setVideoUrl(url)

    try {
      setProcessingStatus('uploading')
      const uploadResult = await videoService.uploadVideo(file, (pct) => setUploadProgress(pct))
      setVideoId(uploadResult.video_id)

      const cameraId = `upload_${uploadResult.video_id.substring(0, 8)}`
      setSelectedCamera(cameraId)
      setProcessingStatus('idle')

      if (autoAnalyze) {
        setTimeout(() => handleStartProcessing(uploadResult.video_id, cameraId), 400)
      }
    } catch (error) {
      setProcessingStatus('error')
      if (axios.isAxiosError(error)) {
        const d = error.response?.data?.detail
        if (error.response?.status === 413 && d && typeof d === 'object' && 'max_mb' in d) {
          setPlaybackError(`Video too large (server max ${(d as { max_mb: number }).max_mb} MB).`)
        } else {
          setPlaybackError('Upload failed. Confirm the backend is running and try again.')
        }
      } else {
        setPlaybackError('Upload failed. Confirm the backend is running and try again.')
      }
    }
  }

  const handleStartProcessing = async (overrideVideoId?: string, overrideCameraId?: string) => {
    const vid = overrideVideoId ?? videoId
    if (!vid) return
    if (statusPollRef.current) {
      clearInterval(statusPollRef.current)
      statusPollRef.current = null
    }
    setPlaybackError(null)
    setPlaybackMode(false)
    setFrameResults([])
    setProcessingStatus('processing')
    setProcessing(true)

    const cameraId = overrideCameraId || selectedCamera || `upload_${vid.substring(0, 8)}`
    try {
      await new Promise((resolve) => setTimeout(resolve, 300))
      await videoService.processVideo(vid, {
        camera_id: cameraId,
        show_window: openCvWindow,
      })

      statusPollRef.current = setInterval(async () => {
        try {
          const status = await videoService.getStatus(vid)
          if (status.status === 'completed') {
            if (statusPollRef.current) {
              clearInterval(statusPollRef.current)
              statusPollRef.current = null
            }
            setProcessingStatus('completed')
            setProcessing(false)

            if (status.return_code !== undefined && status.return_code !== 0) {
              setPlaybackError(
                `Processing failed (exit code ${status.return_code}). Check backend logs. If torch/ultralytics are missing, run: cd ai && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`,
              )
            } else {
              try {
                const results = await playbackService.loadFrameResults(vid)
                setFrameResults(results)
                setPlaybackMode(true)
              } catch {
                setPlaybackError('Processing finished but results could not be loaded. Press "Load saved results" to retry.')
              }
            }
          }
        } catch {
          /* status check errors are non-fatal */
        }
      }, 2000)
    } catch {
      setProcessingStatus('error')
      setProcessing(false)
      setPlaybackError('Failed to start AI processing. Backend may be down — see browser console.')
    }
  }

  const handleResetUpload = () => {
    if (statusPollRef.current) {
      clearInterval(statusPollRef.current)
      statusPollRef.current = null
    }
    if (videoUrl) URL.revokeObjectURL(videoUrl)
    setUploadedVideo(null)
    setVideoUrl('')
    setVideoId(null)
    setFrameResults([])
    setPlaybackMode(false)
    setProcessing(false)
    setProcessingStatus('idle')
    setUploadProgress(0)
    setPlaybackError(null)
    setAlerts([])
    setRiskHistory({})
    setFocusedSwimmerId(null)
  }

  const loadPlaybackData = async () => {
    if (!videoId) return
    setPlaybackError(null)
    try {
      const results = await playbackService.loadFrameResults(videoId)
      setFrameResults(results)
      setPlaybackMode(true)
    } catch {
      setPlaybackError('Analysis results not available yet. Run processing first.')
    }
  }

  useEffect(() => {
    return () => {
      if (videoUrl) URL.revokeObjectURL(videoUrl)
    }
  }, [videoUrl])

  useEffect(() => {
    return () => {
      if (statusPollRef.current) {
        clearInterval(statusPollRef.current)
        statusPollRef.current = null
      }
    }
  }, [])

  // -----------------------------------------------------------------
  // Alert + focus handlers
  // -----------------------------------------------------------------
  const handleAcknowledgeAlert = async (alertId: string) => {
    // Optimistic local ack, then best-effort backend (alert may not exist in DB).
    setAlerts((prev) => prev.map((a) => (a.alert_id === alertId ? { ...a, acknowledged: true } : a)))
    void apiService.acknowledgeAlert(alertId, 'lifeguard-ui')
  }

  const seekVideoToBboxCentre = (trackId: number) => {
    const video = videoElementRef.current
    if (!video) return
    // Find the most recent frame containing this track, then seek to its timestamp.
    for (let i = frameResults.length - 1; i >= 0; i--) {
      const frame = frameResults[i]
      if ((frame.swimmers ?? []).some((s) => s.track_id === trackId)) {
        const seconds = Math.max(0, (frame.timestamp_ms ?? 0) / 1000)
        try {
          video.currentTime = seconds
        } catch {
          /* ignore unseekable streams */
        }
        return
      }
    }
  }

  const handleFocusSwimmer = (swimmerId: number) => {
    setFocusedSwimmerId(swimmerId)
    seekVideoToBboxCentre(swimmerId)
  }

  const handleExitFocus = () => setFocusedSwimmerId(null)

  const handleMarkSafe = (trackId: number) => {
    // Ack any open alerts for this swimmer.
    const ack = alerts.filter((a) => a.swimmer_id === trackId && !a.acknowledged)
    ack.forEach((a) => void handleAcknowledgeAlert(a.alert_id))
    setFocusedSwimmerId(null)
  }

  const handleDispatchRescue = (trackId: number) => {
    // Log into incident timeline (no comms integration yet — visible to operator).
    console.info(`[incident] Rescue dispatched for track ${trackId} at ${new Date().toISOString()}`)
  }

  const toggleAudio = () => {
    const newState = !audioEnabled
    setAudioEnabled(newState)
    audioAlertService.setEnabled(newState)
  }

  // -----------------------------------------------------------------
  // Derived view-state
  // -----------------------------------------------------------------
  const focusedSwimmer = useMemo(
    () => (focusedSwimmerId != null ? swimmers.find((s) => s.track_id === focusedSwimmerId) ?? null : null),
    [focusedSwimmerId, swimmers],
  )
  const videoDimensions = useMemo(() => {
    if (frameResults.length > 0) {
      return { width: frameResults[0].video_width, height: frameResults[0].video_height }
    }
    return undefined
  }, [frameResults])

  const showApiBanner = apiHealthy === false
  const showWsBanner = apiHealthy !== false && !wsConnected && uploadedVideo != null

  return (
    <div className="app-bg min-h-screen text-slate-200 antialiased">
      <Header
        selectedCamera={selectedCamera}
        isConnected={wsConnected}
        apiHealthy={apiHealthy}
        processingStatus={processingStatus}
        frameCount={frameResults.length}
      />

      <VideoCommandStrip
        uploadedVideo={uploadedVideo}
        uploadProgress={uploadProgress}
        processingStatus={processingStatus}
        processing={processing}
        maxUploadBytes={maxUploadBytes}
        onVideoFile={handleVideoSelected}
        onResetUpload={handleResetUpload}
      />

      {/* Connectivity banners (non-blocking, dismissible isn't needed — they auto-clear) */}
      {(showApiBanner || showWsBanner) && (
        <div className="mx-auto mt-4 max-w-[1680px] px-4 sm:px-8">
          {showApiBanner && (
            <div
              role="alert"
              className="mb-2 rounded-xl border border-red-500/40 bg-red-950/60 px-4 py-3 text-sm font-medium text-red-100"
            >
              Backend API is unreachable. Live data and processing are paused — check the backend server.
            </div>
          )}
          {showWsBanner && (
            <div
              role="status"
              className="mb-2 rounded-xl border border-amber-500/35 bg-amber-950/40 px-4 py-3 text-sm font-medium text-amber-100"
            >
              Live stream disconnected — auto-reconnecting. Recent frames remain on screen.
            </div>
          )}
        </div>
      )}

      <main className="mx-auto max-w-[1680px] space-y-8 px-4 py-6 sm:px-8 sm:py-8">
        {/* === Above the fold: VIDEO + PRIORITY ALERTS === */}
        <section aria-label="Operations" className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-8">
            <div className="card card-elevated cc-enter overflow-hidden p-5 sm:p-6">
              <div className="mb-5 flex flex-wrap items-start justify-between gap-3 border-b border-slate-700/40 pb-4">
                <div>
                  <p className="card-title">Live feed</p>
                  <h2 className="card-title-lg mt-1">
                    {uploadedVideo ? 'Analysis workspace' : 'Upload patrol clip'}
                  </h2>
                </div>
                {uploadedVideo && (
                  <div className="flex flex-wrap items-center gap-2">
                    {processing && (
                      <span className="status-pill border border-red-500/40 bg-red-950/50 text-red-100">
                        Live · AI
                      </span>
                    )}
                    {playbackMode && (
                      <span className="status-pill border border-emerald-500/35 bg-emerald-950/40 text-emerald-100">
                        Playback
                      </span>
                    )}
                    <button
                      onClick={toggleBoundingBoxes}
                      className={`btn-toggle ${showBoundingBoxes ? 'btn-toggle-active' : 'btn-toggle-inactive'}`}
                    >
                      {showBoundingBoxes ? '✓ ' : ''}Boxes
                    </button>
                    <button
                      onClick={toggleZones}
                      className={`btn-toggle ${showZones ? 'btn-toggle-active' : 'btn-toggle-inactive'}`}
                    >
                      {showZones ? '✓ ' : ''}Zones
                    </button>
                    <button
                      type="button"
                      onClick={handleResetUpload}
                      disabled={processing || processingStatus === 'uploading'}
                      className="btn-secondary disabled:cursor-not-allowed disabled:opacity-45"
                      title="Clear clip and workspace"
                    >
                      New video
                    </button>
                  </div>
                )}
              </div>

              {!uploadedVideo ? (
                <div className="space-y-3">
                  {playbackError && (
                    <div
                      role="alert"
                      className="flex items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-950/35 px-4 py-3 text-amber-100"
                    >
                      <span className="text-sm font-medium">{playbackError}</span>
                      <button
                        type="button"
                        onClick={() => setPlaybackError(null)}
                        className="shrink-0 rounded-lg px-2 py-1 text-xs font-semibold text-amber-200 hover:bg-amber-900/50"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                  <VideoUploader
                    onVideoSelected={handleVideoSelected}
                    uploadProgress={uploadProgress}
                    stage={processingStatus === 'uploading' ? 'uploading' : 'idle'}
                    maxUploadBytes={maxUploadBytes}
                    statusMessage={
                      processingStatus === 'uploading' ? `Uploading ${uploadProgress}%` : undefined
                    }
                    onValidationError={(m) => setPlaybackError(m)}
                  />
                  <label className="inline-flex items-center gap-2 text-sm text-slate-300">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-blue-600"
                      checked={autoAnalyze}
                      onChange={(e) => setAutoAnalyze(e.target.checked)}
                    />
                    <span>
                      <span className="font-medium">Auto-analyze after upload</span>
                      <span className="ml-1 text-slate-500">Starts the pipeline immediately.</span>
                    </span>
                  </label>
                  {IS_DEV && (
                    <label className="ml-4 inline-flex items-center gap-2 text-sm text-slate-300">
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-cyan-600"
                        checked={openCvWindow}
                        onChange={(e) => setOpenCvWindow(e.target.checked)}
                      />
                      <span>
                        <span className="font-medium">Also open OpenCV window (dev)</span>
                      </span>
                    </label>
                  )}
                </div>
              ) : (
                <div className="space-y-4">
                  {playbackError && (
                    <div
                      role="alert"
                      className="flex items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-950/35 px-4 py-3 text-amber-100"
                    >
                      <span className="text-sm font-medium">{playbackError}</span>
                      <button
                        type="button"
                        onClick={() => setPlaybackError(null)}
                        className="shrink-0 rounded-lg px-2 py-1 text-xs font-semibold text-amber-200 hover:bg-amber-900/50"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                  <VideoPlayer
                    frameResults={frameResults}
                    showBoundingBoxes={showBoundingBoxes}
                    showZones={showZones}
                    cameraId={selectedCamera}
                    videoUrl={videoUrl}
                    isLive={processing}
                    highlightedTrackId={focusedSwimmerId}
                    videoElementRef={videoElementRef}
                  />

                  {!processing &&
                    (processingStatus === 'idle' ||
                      processingStatus === 'completed' ||
                      processingStatus === 'error') && (
                      <button
                        type="button"
                        onClick={() => handleStartProcessing()}
                        className="btn-primary w-full py-3.5"
                      >
                        {processingStatus === 'idle' ? 'Run AI analysis' : 'Re-run AI analysis'}
                      </button>
                    )}

                  {processingStatus === 'uploading' && (
                    <div className="space-y-2 rounded-xl border border-sky-500/25 bg-sky-950/40 p-4">
                      <div className="flex items-center justify-between">
                        <div className="font-medium text-sky-100">Uploading video…</div>
                        <div className="text-sm font-semibold tabular-nums text-sky-200">{uploadProgress}%</div>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className="h-full bg-gradient-to-r from-blue-500 to-cyan-500 transition-all"
                          style={{ width: `${Math.max(3, uploadProgress)}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {processing && (
                    <div className="flex items-center gap-3 rounded-xl border border-cyan-500/25 bg-slate-950/50 p-4">
                      <div className="h-5 w-5 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className="relative flex h-2 w-2">
                            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-500 opacity-75" />
                            <span className="relative inline-flex h-2 w-2 rounded-full bg-red-500" />
                          </span>
                          <span className="font-medium text-cyan-100">Live · AI processing</span>
                        </div>
                        <div className="text-sm text-slate-400 tabular-nums">
                          {frameResults.length > 0
                            ? `${frameResults.length} frames processed · ${swimmers.length} swimmer${swimmers.length === 1 ? '' : 's'} tracked`
                            : 'Warming up the pipeline…'}
                        </div>
                      </div>
                    </div>
                  )}

                  {playbackMode && (
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/25 bg-emerald-950/30 p-4">
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wide text-emerald-300/90">Playback</div>
                        <div className="mt-0.5 text-sm font-medium text-emerald-100">
                          {frameResults.length} frames · overlays synced to timeline
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setPlaybackMode(false)}
                        className="btn-secondary"
                      >
                        Exit playback
                      </button>
                    </div>
                  )}

                  {!playbackMode && !processing && processingStatus === 'completed' && (
                    <button
                      type="button"
                      onClick={loadPlaybackData}
                      className="w-full rounded-xl border border-emerald-500/40 bg-emerald-600 py-3.5 text-sm font-semibold text-white shadow-md transition hover:bg-emerald-500"
                    >
                      Load saved results for replay
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* Swimmer board sits directly under the video — operator's primary triage table. */}
            <SwimmerList
              swimmers={swimmers}
              onFocus={handleFocusSwimmer}
              focusedTrackId={focusedSwimmerId}
            />
          </div>

          {/* Priority alerts column — always above the fold on desktop. */}
          <aside className="space-y-5 lg:col-span-4">
            <div className="card card-elevated flex items-center justify-between gap-3 p-4 sm:p-5 cc-enter">
              <div>
                <p className="card-title">Audio</p>
                <p className="mt-0.5 text-sm text-slate-400">Spoken alerts for emergency / alert levels</p>
              </div>
              <button
                type="button"
                onClick={toggleAudio}
                className={`btn-toggle shrink-0 px-4 py-2 ${
                  audioEnabled ? 'btn-toggle-active bg-emerald-600 hover:bg-emerald-700' : 'btn-toggle-inactive'
                }`}
              >
                {audioEnabled ? 'Sound on' : 'Muted'}
              </button>
            </div>

            <PriorityDashboard
              alerts={alerts}
              onAcknowledge={handleAcknowledgeAlert}
              onFocus={handleFocusSwimmer}
            />

            <section className="card card-elevated p-5 sm:p-6" aria-label="System status">
              <p className="card-title">Connectivity</p>
              <h3 className="card-title-lg mt-1 mb-4">System status</h3>
              <dl className="space-y-3 text-sm">
                <div className="flex justify-between gap-3 border-b border-slate-700/40 pb-2.5">
                  <dt className="text-slate-400">Backend API</dt>
                  <dd className={`font-semibold ${
                    apiHealthy === false ? 'text-red-400' : apiHealthy ? 'text-emerald-400' : 'text-amber-400'
                  }`}>
                    {apiHealthy === false ? 'Unreachable' : apiHealthy ? 'Online' : 'Checking…'}
                  </dd>
                </div>
                <div className="flex justify-between gap-3 border-b border-slate-700/40 pb-2.5">
                  <dt className="text-slate-400">WebSocket</dt>
                  <dd className={`font-semibold ${wsConnected ? 'text-emerald-400' : 'text-red-400'}`}>
                    {wsConnected ? 'Connected' : 'Disconnected'}
                  </dd>
                </div>
                <div className="flex justify-between gap-3 border-b border-slate-700/40 pb-2.5">
                  <dt className="text-slate-400">AI pipeline</dt>
                  <dd className={`font-semibold ${swimmers.length > 0 ? 'text-emerald-400' : 'text-amber-400'}`}>
                    {swimmers.length > 0 ? 'Active' : 'Waiting'}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-400">Data stream</dt>
                  <dd
                    className={`font-semibold ${
                      frameResults.length > 0 ? 'text-emerald-400' : wsConnected ? 'text-amber-400' : 'text-slate-500'
                    }`}
                    title={frameResults.length > 0 ? 'Frames received from backend' : wsConnected ? 'Connected, waiting for frames' : 'Not connected'}
                  >
                    {frameResults.length > 0 ? `Receiving (${frameResults.length})` : wsConnected ? 'No frames yet' : '—'}
                  </dd>
                </div>
              </dl>
            </section>
          </aside>
        </section>

        {/* === Secondary: environment & stats (collapsed when video active) === */}
        <details className="card card-elevated cc-enter overflow-hidden" open={!uploadedVideo}>
          <summary className="flex cursor-pointer items-center justify-between gap-3 px-5 py-4 sm:px-6">
            <div>
              <p className="card-title">Environment & overview</p>
              <h3 className="card-title-lg mt-0.5">Coastal context · tracking aggregates</h3>
            </div>
            <span className="text-xs font-medium text-slate-400">click to toggle</span>
          </summary>
          <div className="space-y-8 border-t border-slate-700/40 px-5 py-6 sm:px-6">
            <section aria-label="Coastal conditions">
              <SectionHeader
                kicker="Environment"
                title="Marine & surface conditions"
                description="Live Open-Meteo context for the default patrol coordinates."
              />
              <CoastalConditionsPanel />
            </section>
            <section aria-label="Statistics">
              <SectionHeader
                kicker="Situation"
                title="Tracking overview"
                description="Aggregates from the current feed — updates as detections arrive."
              />
              <DetailedStats swimmers={swimmers} />
            </section>
          </div>
        </details>
      </main>

      {/* DEV-only surfaces (debug panel + raw state) */}
      {IS_DEV && (
        <DataDebugPanel swimmers={swimmers} isConnected={wsConnected} selectedCamera={selectedCamera} />
      )}

      {focusedSwimmer && (
        <FocusMode
          swimmer={focusedSwimmer}
          onExit={handleExitFocus}
          videoElementRef={videoElementRef}
          videoDimensions={videoDimensions}
          riskHistory={riskHistory[focusedSwimmer.track_id] ?? []}
          onMarkSafe={handleMarkSafe}
          onDispatchRescue={handleDispatchRescue}
        />
      )}
    </div>
  )
}

export default App
