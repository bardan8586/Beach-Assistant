/**
 * PriorityDashboard — top-of-queue alerts the lifeguard must act on now.
 *
 * Visual design goals:
 *  - read in <1 second under stress (level, track, zone, action)
 *  - one button to acknowledge, one to focus on video
 *  - no audio side-effects here (App owns the single audio pipeline)
 *  - shows acknowledged tail collapsed so we don't lose the audit trail
 */

import type { AlertData } from '../../types/frameResult'

interface PriorityDashboardProps {
  alerts: AlertData[]
  onAcknowledge: (alertId: string) => void
  onFocus: (swimmerId: number) => void
}

const LEVEL_STYLE: Record<string, { bg: string; ring: string; badge: string; label: string }> = {
  emergency: {
    bg: 'bg-gradient-to-br from-red-600 to-red-700',
    ring: 'ring-red-500/70',
    badge: 'bg-white text-red-700',
    label: 'EMERGENCY',
  },
  alert: {
    bg: 'bg-gradient-to-br from-orange-500 to-orange-600',
    ring: 'ring-orange-400/60',
    badge: 'bg-white text-orange-700',
    label: 'ALERT',
  },
  watch: {
    bg: 'bg-gradient-to-br from-amber-500 to-amber-600',
    ring: 'ring-amber-400/55',
    badge: 'bg-white text-amber-800',
    label: 'WATCH',
  },
}

const LEVEL_ORDER: Record<string, number> = { emergency: 0, alert: 1, watch: 2 }

export default function PriorityDashboard({ alerts, onAcknowledge, onFocus }: PriorityDashboardProps) {
  const open = alerts
    .filter((a) => !a.acknowledged)
    .sort((a, b) => {
      const lvl = (LEVEL_ORDER[a.level] ?? 9) - (LEVEL_ORDER[b.level] ?? 9)
      return lvl !== 0 ? lvl : b.risk_score - a.risk_score
    })

  const top = open.slice(0, 3)
  const overflow = open.length - top.length
  const ackCount = alerts.filter((a) => a.acknowledged).length

  if (top.length === 0) {
    return (
      <section className="card card-elevated p-7 text-center cc-enter" aria-label="Priority alerts">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/15 ring-1 ring-emerald-400/30">
          <span className="text-sm font-bold tracking-wider text-emerald-300">OK</span>
        </div>
        <h2 className="text-lg font-semibold text-slate-100">No open priority alerts</h2>
        <p className="mt-1.5 text-sm text-slate-400">
          Highest-severity items will surface here automatically.
        </p>
        {ackCount > 0 && (
          <p className="mt-4 text-xs text-slate-500">{ackCount} acknowledged on file</p>
        )}
      </section>
    )
  }

  return (
    <div className="space-y-4">
      <div className="card card-elevated flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5 cc-enter">
        <div className="flex items-center gap-3">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-60" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-red-500" />
          </span>
          <div>
            <p className="card-title">Queue</p>
            <h2 className="card-title-lg">Priority alerts</h2>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 text-xs font-semibold">
          <span className="rounded-md border border-red-500/35 bg-red-950/45 px-2 py-1 text-red-100">
            E {alerts.filter((a) => a.level === 'emergency' && !a.acknowledged).length}
          </span>
          <span className="rounded-md border border-orange-500/35 bg-orange-950/40 px-2 py-1 text-orange-100">
            A {alerts.filter((a) => a.level === 'alert' && !a.acknowledged).length}
          </span>
          <span className="rounded-md border border-amber-500/35 bg-amber-950/35 px-2 py-1 text-amber-100">
            W {alerts.filter((a) => a.level === 'watch' && !a.acknowledged).length}
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {top.map((alert) => {
          const style = LEVEL_STYLE[alert.level] ?? LEVEL_STYLE.watch
          const isEmergency = alert.level === 'emergency'
          return (
            <article
              key={alert.alert_id}
              className={`overflow-hidden rounded-2xl shadow-lg ring-2 ${style.ring} ${style.bg} ${isEmergency ? 'animate-pulse-slow' : ''}`}
            >
              <div className="p-4 sm:p-5">
                <div className="mb-3 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`rounded-md px-2 py-0.5 text-[10px] font-bold tracking-widest ${style.badge}`}>
                        {style.label}
                      </span>
                      <h3 className="truncate text-xl font-bold text-white sm:text-2xl">
                        Track #{alert.swimmer_id}
                      </h3>
                    </div>
                    <p className="mt-1 text-xs font-medium text-white/90 sm:text-sm">
                      {alert.zone.toUpperCase()} · {alert.duration.toFixed(0)}s · {(alert.confidence * 100).toFixed(0)}% conf
                    </p>
                  </div>
                  <div className="shrink-0 rounded-lg border border-white/30 bg-black/15 px-3 py-1.5 text-right">
                    <div className="text-xl font-bold tabular-nums text-white sm:text-2xl">
                      {alert.risk_score.toFixed(0)}
                    </div>
                    <div className="text-[9px] font-semibold uppercase tracking-wider text-white/85">Risk</div>
                  </div>
                </div>

                <p className="mb-3 text-sm font-medium leading-snug text-white/95">{alert.context}</p>

                <div className="mb-3 rounded-xl bg-white px-3.5 py-2.5 shadow-inner">
                  <p className="text-sm font-semibold text-slate-800 sm:text-[15px]">{alert.action_recommended}</p>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => onFocus(alert.swimmer_id)}
                    className="rounded-xl border border-white/35 bg-black/25 py-2.5 text-sm font-semibold text-white transition hover:bg-black/40"
                  >
                    Focus on video
                  </button>
                  <button
                    type="button"
                    onClick={() => onAcknowledge(alert.alert_id)}
                    className="rounded-xl bg-white py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-100"
                  >
                    Acknowledge
                  </button>
                </div>
              </div>
            </article>
          )
        })}
      </div>

      {overflow > 0 && (
        <p className="text-center text-xs text-slate-500">
          + {overflow} more open alert{overflow === 1 ? '' : 's'} below the top 3.
        </p>
      )}

      {ackCount > 0 && (
        <p className="text-center text-[11px] text-slate-500">
          {ackCount} acknowledged alert{ackCount === 1 ? '' : 's'} on file
        </p>
      )}
    </div>
  )
}
