/**
 * Video Player Component
 * ======================
 * Display video feed with PIXEL-PERFECT bounding boxes and TIMESTAMP-SYNCED overlays
 * 
 * KEY FEATURES:
 * - Uses FrameResult schema for accurate coordinate mapping
 * - Timestamp-based frame selection (not event-based)
 * - Exact scaling from video coordinates to canvas coordinates
 * - Risk-based color coding for lifeguard visibility
 */

import { useRef, useEffect, useState, useMemo } from 'react'
import type { FrameResult, SwimmerData } from '../../types/frameResult'
import { API_BASE_URL } from '../../utils/constants'
import TrackIntelligence from './TrackIntelligence'

// Risk-based colors for lifeguard decision-making.
// Backend emits UPPER-CASE risk_level ('LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL');
// keep keys upper-case here so lookups don't fall back to green for HIGH/CRITICAL.
const RISK_COLORS: Record<string, string> = {
  LOW: '#10B981',
  MEDIUM: '#F59E0B',
  HIGH: '#EF4444',
  CRITICAL: '#DC2626',
}

function riskColor(level: string | undefined): string {
  return RISK_COLORS[(level ?? 'LOW').toUpperCase()] ?? RISK_COLORS.LOW
}

interface VideoPlayerProps {
  frameResults: FrameResult[]
  showBoundingBoxes: boolean
  showHeatmap?: boolean
  showZones: boolean
  cameraId: string
  videoUrl?: string
  isLive?: boolean
  /** Track ID to spotlight (drawn in white, others dimmed). Set from Focus Mode / alert click. */
  highlightedTrackId?: number | null
  /** Imperative seek-to-time (seconds). Used by alert "Focus on video" actions. */
  videoElementRef?: React.RefObject<HTMLVideoElement | null>
}

export default function VideoPlayer({
  frameResults,
  showBoundingBoxes,
  showHeatmap = false,
  showZones,
  cameraId,
  videoUrl,
  isLive = false,
  highlightedTrackId = null,
  videoElementRef,
}: VideoPlayerProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const localVideoRef = useRef<HTMLVideoElement>(null)
  // Expose video element to parent (Focus Mode, alert click → seek).
  const videoRef = videoElementRef ?? localVideoRef
  const containerRef = useRef<HTMLDivElement>(null)
  const animationFrameRef = useRef<number | null>(null)
  
  // Playback frame (timestamp-synced to the <video> head)
  const [playbackFrame, setPlaybackFrame] = useState<FrameResult | null>(null)
  const [viewport, setViewport] = useState({width: 0, height: 0})
  const [showTrails, setShowTrails] = useState(true)
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => setViewport({width: entry.contentRect.width, height: entry.contentRect.height}))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  // Video dimensions from FrameResult (source of truth) — derived to avoid setState in effect
  const videoDimensions = useMemo(() => {
    if (frameResults.length > 0) {
      const first = frameResults[0]
      return { width: first.video_width, height: first.video_height }
    }
    return { width: 1280, height: 720 }
  }, [frameResults])

  // 🔴 LIVE MODE: the AI streams frames faster than (and independently of) the
  // uploaded <video>'s playback head. During live processing the operator usually
  // hasn't pressed play, so video.currentTime stays at 0 and the time-sync below
  // would only ever show frame 0's boxes. Instead, always render the newest frame.
  const liveFrame = useMemo(() => {
    if (!isLive || frameResults.length === 0) return null
    let latest = frameResults[0]
    for (const f of frameResults) {
      if (f.frame_index >= latest.frame_index) latest = f
    }
    return latest
  }, [isLive, frameResults])

  const currentFrameResult = frameResults.length === 0 ? null : isLive && !videoUrl ? liveFrame : playbackFrame && frameResults[0].video_id === playbackFrame.video_id ? playbackFrame : null

  // 🎯 PLAYBACK SYNC: match overlays to the <video> playback head using timestamp
  // (or frame_index fallback). Disabled while live (handled by the effect above).
  useEffect(() => {
    if (isLive && !videoUrl) return
    const video = videoRef.current
    if (!video || frameResults.length === 0) return

    const syncFrameToVideoTime = () => {
      const currentTimeMs = video.currentTime * 1000
      const durationMs = (video.duration || 0) * 1000
      const maxFrameIndex = Math.max(...frameResults.map((f) => f.frame_index))

      // Use timestamp sync only if timestamps look like video time (0..duration), not Unix
      const useTimestampSync =
        frameResults[0].timestamp_ms < 1e10 && frameResults[frameResults.length - 1].timestamp_ms < 1e10

      let closestFrame: FrameResult | null = null

      if (useTimestampSync && durationMs > 0) {
        let minDiff = Infinity
        for (const frame of frameResults) {
          const diff = Math.abs(frame.timestamp_ms - currentTimeMs)
          if (diff < minDiff) {
            minDiff = diff
            closestFrame = frame
          }
          if (frame.timestamp_ms > currentTimeMs + 500) break
        }
      } else {
        // Fallback: sync by frame_index (handles wrong/legacy timestamp data)
        const t = durationMs > 0 ? currentTimeMs / durationMs : 0
        const targetIndex = t * maxFrameIndex
        let minDiff = Infinity
        for (const frame of frameResults) {
          const diff = Math.abs(frame.frame_index - targetIndex)
          if (diff < minDiff) {
            minDiff = diff
            closestFrame = frame
          }
        }
      }

      const next = closestFrame && (!useTimestampSync || Math.abs(closestFrame.timestamp_ms-currentTimeMs) <= 500) ? closestFrame : null
      setPlaybackFrame(prev => prev === next ? prev : next)

      animationFrameRef.current = requestAnimationFrame(syncFrameToVideoTime)
    }

    animationFrameRef.current = requestAnimationFrame(syncFrameToVideoTime)
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current)
      }
    }
  }, [isLive, frameResults, videoRef, videoUrl])

  // 🎨 PIXEL-PERFECT RENDERING (Task 1.4)
  // Draws bounding boxes with exact coordinate mapping
  useEffect(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    // Match canvas size to container
    const rect = container.getBoundingClientRect()
    canvas.width = rect.width
    canvas.height = rect.height

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height)

    // No frame data yet
    if (!currentFrameResult) return

    // 🔑 CRITICAL: Calculate scaling from VIDEO coordinates to CANVAS coordinates
    // videoDimensions = original AI processing resolution (from FrameResult)
    // canvas.width/height = current display size
    const scale = Math.min(canvas.width / videoDimensions.width, canvas.height / videoDimensions.height)
    const scaleX = scale
    const scaleY = scale
    const displayW = videoDimensions.width * scale
    const displayH = videoDimensions.height * scale
    ctx.save()
    ctx.translate((canvas.width-displayW)/2, (canvas.height-displayH)/2)
    ctx.beginPath()
    ctx.rect(0,0,displayW,displayH)
    ctx.clip()

    const scene = currentFrameResult.scene
    const shoreYpx = scene?.shore_line_y ?? null
    const horizonYpx = scene?.horizon_y ?? null
    if (showZones && shoreYpx != null && horizonYpx != null && shoreYpx > horizonYpx) {
      ctx.lineWidth=1.5
      ctx.strokeStyle='#67e8f9'
      ctx.setLineDash([7,5])
      for (const y of [shoreYpx,horizonYpx]) {
        ctx.beginPath();ctx.moveTo(0,y*scaleY);ctx.lineTo(displayW,y*scaleY);ctx.stroke()
      }
      ctx.setLineDash([])
    }
    if (showTrails) {
      const now = currentFrameResult.timestamp_ms
      const recent = frameResults.filter(f => f.timestamp_ms <= now && f.timestamp_ms >= now - 3500)
      for (const swimmer of currentFrameResult.swimmers) {
        ctx.strokeStyle = riskColor(swimmer.risk_level)
        ctx.lineWidth = 2
        ctx.globalAlpha = 0.8
        ctx.beginPath()
        let previous: number | null = null
        for (const f of recent) {
          const t = f.swimmers.find(p=>p.track_id===swimmer.track_id)
          if (!t) {previous=null;continue}
          const x=(t.bbox.x+t.bbox.w/2)*scaleX, y=(t.bbox.y+t.bbox.h/2)*scaleY
          if(previous===null || f.timestamp_ms-previous>750) ctx.moveTo(x,y)
          else ctx.lineTo(x,y)
          previous=f.timestamp_ms
        }
        ctx.stroke()
      }
      ctx.globalAlpha=1
    }

    if (showBoundingBoxes && currentFrameResult.swimmers) {
      currentFrameResult.swimmers.forEach((swimmer: SwimmerData) => {
        const { x, y, w, h } = swimmer.bbox

        // Distance from shore in video px (signed → positive = on the water side
        // of the shore line). Helps the operator read overlays correctly even on
        // imperfect scene calibration.
        const footY = y + h
        const distFromShorePx = shoreYpx != null ? shoreYpx - footY : null
        const distPct =
          distFromShorePx != null && videoDimensions.height > 0
            ? Math.round((distFromShorePx / videoDimensions.height) * 100)
            : null

        const level = (swimmer.risk_level ?? 'LOW').toUpperCase()
        const isHighlighted =
          highlightedTrackId != null && swimmer.track_id === highlightedTrackId
        const dimmed = highlightedTrackId != null && !isHighlighted
        const color = isHighlighted ? '#FFFFFF' : riskColor(level)

        const scaledX = x * scaleX
        const scaledY = y * scaleY
        const scaledW = w * scaleX
        const scaledH = h * scaleY

        ctx.save()
        if (dimmed) {
          ctx.globalAlpha = 0.35
        }
        const strokeWidth = isHighlighted ? 5 : level === 'CRITICAL' ? 5 : level === 'HIGH' ? 4 : 3
        // Two-pass stroke keeps boxes visible on bright sand, foam, and white water.
        ctx.strokeStyle = 'rgba(2, 6, 23, 0.9)'
        ctx.lineWidth = strokeWidth + 4
        ctx.strokeRect(scaledX, scaledY, scaledW, scaledH)

        ctx.strokeStyle = color
        ctx.lineWidth = strokeWidth
        if (isHighlighted) {
          ctx.shadowColor = riskColor(level)
          ctx.shadowBlur = 16
        }
        ctx.strokeRect(scaledX, scaledY, scaledW, scaledH)
        ctx.restore()

        const labelText = `#${swimmer.track_id} · ${Math.round(swimmer.confidence*100)}%`
        ctx.font = 'bold 13px Arial'
        const labelWidth = ctx.measureText(labelText).width + 12
        const labelHeight = 19
        const labelY = Math.max(0, scaledY-labelHeight)
        
        ctx.fillStyle = 'rgba(2, 6, 23, 0.92)'
        ctx.fillRect(scaledX - 2, labelY - 2, labelWidth + 4, labelHeight + 4)
        ctx.fillStyle = color
        ctx.fillRect(scaledX, labelY, labelWidth, labelHeight)

        // Draw label text
        ctx.fillStyle = '#07131e'
        ctx.fillText(labelText, scaledX + 6, labelY + 13)
        
        // Sub-label: zone + risk score + distance from shore (best-effort) so
        // a peer can read the AI's logic from the screen without guesswork.
        const subLabelParts: string[] = [
          `${swimmer.zone}`,
          `Risk:${swimmer.risk_score.toFixed(0)}`,
        ]
        if (distPct != null) {
          subLabelParts.push(`${distPct > 0 ? '+' : ''}${distPct}% from shore`)
        }
        const subLabel = subLabelParts.join(' · ')
        ctx.font = '11px Arial'
        ctx.lineWidth = 3
        ctx.strokeStyle = 'rgba(2, 6, 23, 0.95)'
        ctx.strokeText(subLabel, scaledX, scaledY + scaledH + 14)
        ctx.fillStyle = color
        ctx.fillText(subLabel, scaledX, scaledY + scaledH + 14)
      })
    }

    ctx.restore()

  }, [currentFrameResult, showBoundingBoxes, showHeatmap, showZones, videoDimensions, highlightedTrackId, viewport, showTrails, frameResults])

  const swimmerCount = currentFrameResult?.swimmers?.length ?? 0
  const activeAlerts = currentFrameResult?.alerts?.length ?? 0

  return (
    <div>
    <div
      ref={containerRef}
      className="relative aspect-video overflow-hidden rounded-2xl bg-slate-950 ring-1 ring-slate-900/60 shadow-inner"
      style={{ borderRadius: 'var(--radius-video)' }}
    >
      {/* Video Element */}
      {videoUrl ? (
        <video
          ref={videoRef as React.RefObject<HTMLVideoElement>}
          src={videoUrl}
          className="w-full h-full object-contain"
          controls
          playsInline
        />
      ) : (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="text-center text-white">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">No video signal</p>
            <p className="text-xl font-medium">Camera {cameraId}</p>
            <p className="mt-2 text-sm text-slate-400">
              {frameResults.length > 0
                ? `${frameResults.length} frames loaded` 
                : 'Waiting for video stream...'}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              API: {API_BASE_URL}
            </p>
          </div>
        </div>
      )}

      {/* Canvas overlay - ALWAYS rendered for pixel-perfect sync */}
      <canvas
        ref={canvasRef}
        className="absolute inset-0 w-full h-full pointer-events-none"
        style={{
          position: 'absolute',
          top: 0,
          right: 0,
          bottom: 0,
          left: 0,
          width: '100%',
          height: '100%',
          zIndex: 10,
        }}
      />

      {/* LIVE indicator — appears when the AI is actively streaming frames */}
      {isLive && (
        <div className="absolute top-3 left-1/2 -translate-x-1/2 z-20 flex items-center gap-2 rounded-full bg-red-600 px-3 py-1 text-xs font-semibold text-white shadow-lg">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-white" />
          </span>
          PROCESSING
        </div>
      )}

      {/* Swimmer count overlay */}
      <div className="absolute top-3 left-3 z-20 space-y-1 rounded-lg bg-black/80 px-3 py-2 backdrop-blur-sm" style={{ borderRadius: 'var(--radius-button)' }}>
        <p className="text-sm font-semibold text-white">Detected people: {swimmerCount}</p>
        {activeAlerts > 0 && (
          <p className="animate-pulse text-xs font-medium text-red-400">
            {activeAlerts} active alert{activeAlerts > 1 ? 's' : ''}
          </p>
        )}
        {currentFrameResult && (
          <p className="text-xs text-slate-400">Frame {currentFrameResult.frame_index} · {(currentFrameResult.timestamp_ms / 1000).toFixed(1)}s</p>
        )}
      </div>

    </div>
    <div className="row" style={{marginTop:10,flexWrap:'wrap'}}>
      <span className="meta">Timestamp-aligned observations · 2D image coordinates</span>
      <button type="button" className="btn-ghost" onClick={()=>setShowTrails(v=>!v)}>{showTrails?'Trails on':'Trails off'}</button>
    </div>
    <TrackIntelligence frames={frameResults} current={currentFrameResult}/>
    </div>
  )
}
