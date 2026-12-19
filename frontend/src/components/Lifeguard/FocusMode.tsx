/**
 * FocusMode — full-screen, single-swimmer view used after operator taps "Focus on video".
 *
 * Big changes from prototype:
 *  - Real cropped/zoomed video of the swimmer's bbox (drawn from the actual <video> element)
 *  - "Mark as Safe" and "Dispatch Rescue" actually fire callbacks the operator wired up
 *  - Risk trend reads from store snapshot so trend persists across remounts
 *  - Keyboard: Esc to exit
 */

import { useEffect, useRef, type RefObject } from 'react'
import type { Swimmer } from '../../types/swimmer'
import { RiskBadge, ZoneBadge, RiskScore } from '../Shared/RiskBadge'

interface FocusModeProps {
  swimmer: Swimmer | null
  onExit: () => void
  /** Ref to the player's <video> element — dereferenced inside effects only. */
  videoElementRef?: RefObject<HTMLVideoElement | null>
  /** Source video pixel size (so we can map bbox correctly to the source). */
  videoDimensions?: { width: number; height: number }
  riskHistory?: number[]
  onMarkSafe?: (trackId: number) => void
  onDispatchRescue?: (trackId: number) => void
}

export default function FocusMode({
  swimmer,
  onExit,
  videoElementRef,
  videoDimensions,
  riskHistory = [],
  onMarkSafe,
  onDispatchRescue,
}: FocusModeProps) {
  const cropCanvasRef = useRef<HTMLCanvasElement>(null)
  const rafRef = useRef<number | null>(null)

  // Esc exits.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onExit()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onExit])

  // Draw a zoomed crop of the live <video> onto a canvas — refreshed each frame.
  // We deliberately read the video ref *inside* the effect/raf loop to keep things
  // outside the render path and avoid stale closures.
  useEffect(() => {
    if (!swimmer) return
    const canvas = cropCanvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const bbox = swimmer.bbox
    const sx = bbox?.x ?? bbox?.x1 ?? 0
    const sy = bbox?.y ?? bbox?.y1 ?? 0
    const sw = bbox?.w ?? ((bbox?.x2 ?? 0) - (bbox?.x1 ?? 0))
    const sh = bbox?.h ?? ((bbox?.y2 ?? 0) - (bbox?.y1 ?? 0))

    const tick = () => {
      const videoElement = videoElementRef?.current ?? null
      if (!videoElement || videoElement.readyState < 2) {
        rafRef.current = requestAnimationFrame(tick)
        return
      }
      const naturalW = videoDimensions?.width ?? videoElement.videoWidth ?? 1280
      const naturalH = videoDimensions?.height ?? videoElement.videoHeight ?? 720
      const pad = Math.max(sw, sh) * 0.6
      const cx = Math.max(0, sx - pad)
      const cy = Math.max(0, sy - pad)
      const cw = Math.min(naturalW - cx, sw + pad * 2)
      const ch = Math.min(naturalH - cy, sh + pad * 2)

      const rect = canvas.getBoundingClientRect()
      canvas.width = rect.width
      canvas.height = rect.height

      ctx.fillStyle = '#000'
      ctx.fillRect(0, 0, canvas.width, canvas.height)
      const scale = Math.min(canvas.width / cw, canvas.height / ch)
      const dw = cw * scale
      const dh = ch * scale
      const dx = (canvas.width - dw) / 2
      const dy = (canvas.height - dh) / 2
      try {
        ctx.drawImage(videoElement, cx, cy, cw, ch, dx, dy, dw, dh)
      } catch {
        /* drawImage can throw if the video isn't decode-ready yet — ignore */
      }
      const boxX = dx + (sx - cx) * scale
      const boxY = dy + (sy - cy) * scale
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 2
      ctx.strokeRect(boxX, boxY, sw * scale, sh * scale)

      rafRef.current = requestAnimationFrame(tick)
    }

    rafRef.current = requestAnimationFrame(tick)
    return () => {
      if (rafRef.current != null) cancelAnimationFrame(rafRef.current)
    }
  }, [swimmer, videoElementRef, videoDimensions])

  if (!swimmer) return null

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex flex-col bg-slate-950/95 backdrop-blur-md"
    >
      <header className="flex items-center justify-between gap-4 border-b border-slate-700/60 bg-slate-900/80 px-6 py-4">
        <div className="flex items-center gap-4 min-w-0">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-cyan-500/15 ring-1 ring-cyan-400/40 text-cyan-200">
            <span className="text-xs font-bold tracking-wider">FOCUS</span>
          </div>
          <div className="min-w-0">
            <h1 className="truncate text-2xl font-semibold text-white">Track #{swimmer.track_id}</h1>
            <p className="text-sm text-slate-400">
              Esc to exit · single-swimmer view
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onExit}
          className="btn-secondary px-5 py-2.5 text-sm"
        >
          Exit focus
        </button>
      </header>

      <div className="grid flex-1 grid-cols-1 gap-6 overflow-auto p-6 lg:grid-cols-5">
        <aside className="space-y-4 lg:col-span-2">
          <section className="card card-elevated p-6 text-center">
            <p className="card-title">Current risk</p>
            <div className="mt-3 flex items-end justify-center gap-3">
              <span className="text-7xl font-black leading-none">
                <RiskScore score={swimmer.risk_score} level={swimmer.risk_level} />
              </span>
            </div>
            <div className="mt-3 flex justify-center gap-2">
              <RiskBadge level={swimmer.risk_level} />
              <ZoneBadge zone={swimmer.zone} />
            </div>
          </section>

          <section className="card card-elevated p-5">
            <p className="card-title">State</p>
            <dl className="mt-3 space-y-2.5 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-slate-400">Behaviour</dt>
                <dd className="font-semibold text-slate-100">{(swimmer.behavior ?? '—').toString().replace(/_/g, ' ')}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-400">Time in water</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-100">
                  {((swimmer.time_in_water ?? 0)).toFixed(0)}s
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-400">Velocity</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-100">
                  {(swimmer.velocity ?? 0).toFixed(1)} px/s
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-400">Confidence</dt>
                <dd className="font-mono font-semibold tabular-nums text-slate-100">
                  {((swimmer.confidence ?? 0) * 100).toFixed(0)}%
                </dd>
              </div>
            </dl>
          </section>

          <section className="card card-elevated p-5">
            <p className="card-title">Risk trend (last {Math.max(1, riskHistory.length)})</p>
            <div className="mt-3 flex h-28 items-end gap-0.5">
              {riskHistory.length === 0 ? (
                <p className="m-auto text-xs text-slate-500">Trend will populate after a few frames.</p>
              ) : riskHistory.map((r, i) => {
                const height = Math.min(100, Math.max(2, r))
                const colour =
                  r >= 75 ? 'bg-red-500'
                    : r >= 50 ? 'bg-amber-500'
                    : r >= 25 ? 'bg-yellow-500'
                    : 'bg-emerald-500'
                return (
                  <div
                    key={i}
                    className={`flex-1 rounded-t ${colour}`}
                    style={{ height: `${height}%` }}
                  />
                )
              })}
            </div>
          </section>
        </aside>

        <section className="lg:col-span-3 space-y-4">
          <div className="card card-elevated overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-700/60 px-5 py-3">
              <p className="card-title">Live crop</p>
            </div>
            <div className="relative aspect-video bg-black">
              <canvas ref={cropCanvasRef} className="absolute inset-0 h-full w-full" />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => onMarkSafe?.(swimmer.track_id)}
              disabled={!onMarkSafe}
              className="rounded-xl border border-emerald-500/40 bg-emerald-600/90 py-4 text-base font-semibold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Mark as safe
            </button>
            <button
              type="button"
              onClick={() => onDispatchRescue?.(swimmer.track_id)}
              disabled={!onDispatchRescue}
              className="rounded-xl border border-red-500/40 bg-red-600 py-4 text-base font-semibold text-white transition hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Dispatch rescue
            </button>
          </div>
          <p className="text-center text-[11px] text-slate-500">
            Actions are logged for the incident record. They do not replace direct radio comms.
          </p>
        </section>
      </div>
    </div>
  )
}
