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

  const currentFrameResult = isLive ? liveFrame : playbackFrame

  // 🎯 PLAYBACK SYNC: match overlays to the <video> playback head using timestamp
  // (or frame_index fallback). Disabled while live (handled by the effect above).
  useEffect(() => {
    if (isLive) return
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

      if (closestFrame) {
        const next = closestFrame
        setPlaybackFrame((prev) =>
          prev && prev.frame_index === next.frame_index ? prev : next,
        )
      }

      animationFrameRef.current = requestAnimationFrame(syncFrameToVideoTime)
    }

    animationFrameRef.current = requestAnimationFrame(syncFrameToVideoTime)
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current)
      }
    }
  }, [isLive, frameResults, videoRef])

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
    const scaleX = canvas.width / videoDimensions.width
    const scaleY = canvas.height / videoDimensions.height

    // Scene awareness: the AI emits shore_line_y and horizon_y in *video* px.
    // We expose them honestly so the operator knows what assumption is in play.
    // The model expects a tower-mounted camera with shore at the bottom of frame
    // and water above it — flag inverted clips in the legend instead of silently
    // mislabelling risk.
    const scene = currentFrameResult.scene
    const shoreYpx = scene?.shore_line_y ?? null
    const horizonYpx = scene?.horizon_y ?? null
    const sceneOriented =
      shoreYpx != null && horizonYpx != null ? shoreYpx > horizonYpx : true

    if (showZones && shoreYpx != null) {
      const shoreY = shoreYpx * scaleY
      const hzY = horizonYpx != null ? horizonYpx * scaleY : 0

      // Shaded "open water" band between horizon and shore.
      const grad = ctx.createLinearGradient(0, hzY, 0, shoreY)
      grad.addColorStop(0, 'rgba(56, 189, 248, 0.05)')   // pale cyan near horizon
      grad.addColorStop(1, 'rgba(239, 68, 68, 0.18)')    // warning red near shore break
      ctx.fillStyle = grad
      ctx.fillRect(0, Math.min(hzY, shoreY), canvas.width, Math.abs(shoreY - hzY))

      // Horizon line — solid, soft cyan.
      if (horizonYpx != null) {
        ctx.strokeStyle = 'rgba(125, 211, 252, 0.9)'
        ctx.lineWidth = 2
        ctx.setLineDash([])
        ctx.beginPath()
        ctx.moveTo(0, hzY)
        ctx.lineTo(canvas.width, hzY)
        ctx.stroke()
        // Label backdrop
        ctx.fillStyle = 'rgba(2, 6, 23, 0.85)'
        ctx.fillRect(8, hzY + 4, 92, 20)
        ctx.fillStyle = 'rgba(125, 211, 252, 1)'
        ctx.font = 'bold 11px Inter, Arial'
        ctx.fillText('HORIZON', 14, hzY + 18)
      }

      // Shore line — dashed, emerald.
      ctx.strokeStyle = '#10B981'
      ctx.lineWidth = 3
      ctx.setLineDash([12, 6])
      ctx.beginPath()
      ctx.moveTo(0, shoreY)
      ctx.lineTo(canvas.width, shoreY)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.fillStyle = 'rgba(2, 6, 23, 0.85)'
      ctx.fillRect(8, shoreY - 22, 92, 20)
      ctx.fillStyle = '#10B981'
      ctx.font = 'bold 11px Inter, Arial'
      ctx.fillText('SHORE', 14, shoreY - 8)

      // "Deeper water →" direction marker on the right edge so the operator
      // immediately reads the scene orientation the AI is using.
      const midY = (hzY + shoreY) / 2
      ctx.fillStyle = 'rgba(2, 6, 23, 0.75)'
      ctx.fillRect(canvas.width - 142, midY - 12, 134, 24)
      ctx.fillStyle = 'rgba(186, 230, 253, 1)'
      ctx.font = 'bold 11px Inter, Arial'
      const dirArrow = sceneOriented ? '↑ deeper water' : '↓ deeper (rotated)'
      ctx.fillText(dirArrow, canvas.width - 134, midY + 4)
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

        const labelText = `ID:${swimmer.track_id} ${level}`
        ctx.font = 'bold 13px Arial'
        const labelWidth = ctx.measureText(labelText).width + 12
        const labelHeight = 22
        
        ctx.fillStyle = 'rgba(2, 6, 23, 0.92)'
        ctx.fillRect(scaledX - 2, scaledY - labelHeight - 2, labelWidth + 4, labelHeight + 4)
        ctx.fillStyle = color
        ctx.fillRect(scaledX, scaledY - labelHeight, labelWidth, labelHeight)

        // Draw label text
        ctx.fillStyle = 'white'
        ctx.fillText(labelText, scaledX + 6, scaledY - 6)
        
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

    // Legend (top-right). Frame counters + risk colour key + a one-line scene
    // sanity check. The orientation note matters: if shore is detected ABOVE
    // the horizon the clip is rotated relative to what the risk model expects.
    if (currentFrameResult) {
      const legendW = 240
      const legendH = 132
      const lx = canvas.width - legendW - 12
      const ly = 12

      ctx.fillStyle = 'rgba(2, 6, 23, 0.82)'
      ctx.fillRect(lx, ly, legendW, legendH)
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.35)'
      ctx.lineWidth = 1
      ctx.strokeRect(lx, ly, legendW, legendH)

      ctx.fillStyle = 'rgba(226, 232, 240, 0.95)'
      ctx.font = 'bold 11px Inter, Arial'
      ctx.fillText('SCENE & RISK', lx + 12, ly + 18)

      ctx.font = '11px Inter, Arial'
      ctx.fillStyle = 'rgba(203, 213, 225, 0.95)'
      ctx.fillText(
        `Frame ${currentFrameResult.frame_index} · ${(currentFrameResult.timestamp_ms / 1000).toFixed(2)}s`,
        lx + 12,
        ly + 36,
      )
      ctx.fillText(
        `Swimmers on screen: ${currentFrameResult.swimmers?.length ?? 0}`,
        lx + 12,
        ly + 52,
      )

      // Risk colour key.
      const keys: Array<[string, string]> = [
        ['CRITICAL', '#DC2626'],
        ['HIGH', '#EF4444'],
        ['MEDIUM', '#F59E0B'],
        ['LOW', '#10B981'],
      ]
      const swatchX = lx + 12
      let row = ly + 70
      ctx.font = '10px Inter, Arial'
      keys.forEach(([label, col]) => {
        ctx.fillStyle = col
        ctx.fillRect(swatchX, row - 8, 10, 10)
        ctx.fillStyle = 'rgba(226, 232, 240, 0.95)'
        ctx.fillText(label, swatchX + 16, row)
        row += 13
      })

      // Scene-orientation honesty bit.
      const note = !sceneOriented
        ? '⚠ Inverted scene: shore above horizon'
        : shoreYpx != null
          ? `Shore Y≈${Math.round(shoreYpx)}px · ${sceneOriented ? 'tower view' : 'rotated'}`
          : 'Scene not calibrated'
      ctx.fillStyle = !sceneOriented ? 'rgba(248, 113, 113, 1)' : 'rgba(148, 163, 184, 1)'
      ctx.font = '10px Inter, Arial'
      ctx.fillText(note, lx + 12, ly + legendH - 10)
    }

  }, [currentFrameResult, showBoundingBoxes, showHeatmap, showZones, videoDimensions, highlightedTrackId])

  const swimmerCount = currentFrameResult?.swimmers?.length ?? 0
  const activeAlerts = currentFrameResult?.alerts?.length ?? 0

  return (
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
          LIVE AI
        </div>
      )}

      {/* Swimmer count overlay */}
      <div className="absolute top-3 left-3 z-20 space-y-1 rounded-lg bg-black/80 px-3 py-2 backdrop-blur-sm" style={{ borderRadius: 'var(--radius-button)' }}>
        <p className="text-sm font-semibold text-white">Swimmers: {swimmerCount}</p>
        {activeAlerts > 0 && (
          <p className="animate-pulse text-xs font-medium text-red-400">
            {activeAlerts} active alert{activeAlerts > 1 ? 's' : ''}
          </p>
        )}
        {currentFrameResult && (
          <p className="text-xs text-slate-400">Frame {currentFrameResult.frame_index} · {(currentFrameResult.timestamp_ms / 1000).toFixed(1)}s</p>
        )}
      </div>

      {/* Water conditions (from scene) */}
      {currentFrameResult?.scene && (
        <div className="absolute top-3 right-3 z-20 rounded-lg border border-slate-600 bg-black/80 px-3 py-2 backdrop-blur-sm" style={{ borderRadius: 'var(--radius-button)' }}>
          <p className="mb-1 text-xs font-medium text-white">Water conditions</p>
          <div className="text-xs space-y-0.5 text-slate-300">
            {currentFrameResult.scene.visibility != null && (
              <div className="flex justify-between gap-4">
                <span>Visibility</span>
                <span className="font-medium text-white">
                  {((currentFrameResult.scene.visibility ?? 0) * 100).toFixed(0)}%
                </span>
              </div>
            )}
            {currentFrameResult.scene.calm_score != null && (
              <div className="flex justify-between gap-4">
                <span>Calm</span>
                <span className="font-medium text-white">
                  {((currentFrameResult.scene.calm_score ?? 0) * 100).toFixed(0)}%
                </span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
