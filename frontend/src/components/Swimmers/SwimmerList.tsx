/**
 * SwimmerList — operator board for tracked swimmer IDs seen during the current run.
 *
 * Built for triage at a glance:
 *  - sortable by risk / zone / time
 *  - shows risk score, level, zone, behaviour, time in water
 *  - row click focuses the swimmer (and on click, jumps the video to their last seen)
 *  - dense desktop, tap-friendly on a tablet at a tower
 */

import { useMemo, useState } from 'react'
import type { Swimmer } from '../../types/swimmer'
import { TRACK_COLORS } from '../../utils/constants'
import { RiskBadge, ZoneBadge, RiskScore } from '../Shared/RiskBadge'

type SortKey = 'risk' | 'zone' | 'time' | 'track'
type SortDir = 'desc' | 'asc'

interface SwimmerListProps {
  swimmers: Swimmer[]
  onFocus?: (trackId: number) => void
  focusedTrackId?: number | null
}

const ZONE_ORDER: Record<string, number> = { DANGER: 0, CAUTION: 1, SAFE: 2 }
const RISK_ORDER: Record<string, number> = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 }

function compareSwimmers(a: Swimmer, b: Swimmer, key: SortKey, dir: SortDir): number {
  const mul = dir === 'desc' ? -1 : 1
  switch (key) {
    case 'risk': {
      const ra = (a.risk_score ?? 0) - (b.risk_score ?? 0)
      if (ra !== 0) return ra * mul
      const la = (RISK_ORDER[(a.risk_level ?? 'LOW').toUpperCase()] ?? 9)
        - (RISK_ORDER[(b.risk_level ?? 'LOW').toUpperCase()] ?? 9)
      return -la * mul
    }
    case 'zone':
      return ((ZONE_ORDER[(a.zone ?? 'SAFE').toUpperCase()] ?? 9)
        - (ZONE_ORDER[(b.zone ?? 'SAFE').toUpperCase()] ?? 9)) * (dir === 'desc' ? -1 : 1)
    case 'time':
      return ((a.time_in_water ?? 0) - (b.time_in_water ?? 0)) * mul
    case 'track':
    default:
      return (a.track_id - b.track_id) * mul
  }
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

export default function SwimmerList({ swimmers, onFocus, focusedTrackId = null }: SwimmerListProps) {
  const [sortKey, setSortKey] = useState<SortKey>('risk')
  const [sortDir, setSortDir] = useState<SortDir>('desc')

  const sorted = useMemo(
    () => [...swimmers].sort((a, b) => compareSwimmers(a, b, sortKey, sortDir)),
    [swimmers, sortKey, sortDir],
  )

  const toggleSort = (k: SortKey) => {
    if (k === sortKey) {
      setSortDir(d => (d === 'desc' ? 'asc' : 'desc'))
    } else {
      setSortKey(k)
      setSortDir(k === 'track' ? 'asc' : 'desc')
    }
  }

  if (swimmers.length === 0) {
    return (
      <section className="card card-elevated p-8 sm:p-10 cc-enter" aria-label="Tracked swimmers">
        <div className="border-b border-slate-700/50 pb-4">
          <p className="card-title">Tracks</p>
          <h3 className="card-title-lg mt-1">Active swimmers</h3>
        </div>
        <div className="py-14 text-center">
          <p className="text-sm font-medium text-slate-300">No active tracks</p>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-500">
            Rows appear here as soon as the AI detects people. Sortable by risk, zone, and time in water.
          </p>
        </div>
      </section>
    )
  }

  const sortIndicator = (k: SortKey) =>
    sortKey === k ? (sortDir === 'desc' ? '↓' : '↑') : ''

  return (
    <section className="card card-elevated overflow-hidden cc-enter" aria-label="Tracked swimmers">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-700/50 bg-slate-950/30 px-5 py-4 sm:px-6">
        <div>
          <p className="card-title">Tracks</p>
          <h3 className="card-title-lg mt-0.5">
            Tracked swimmer IDs ({swimmers.length})
          </h3>
        </div>
        <div className="text-xs font-medium text-slate-500">
          Current-frame count is shown on the video. Click a row to focus a track.
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="table-ops w-full min-w-[820px] text-sm text-slate-300">
          <thead>
            <tr>
              <th
                className="cursor-pointer select-none px-5 py-3 text-left sm:px-6"
                onClick={() => toggleSort('track')}
              >
                Track {sortIndicator('track')}
              </th>
              <th
                className="cursor-pointer select-none px-5 py-3 text-left sm:px-6"
                onClick={() => toggleSort('risk')}
              >
                Risk {sortIndicator('risk')}
              </th>
              <th
                className="cursor-pointer select-none px-5 py-3 text-left sm:px-6"
                onClick={() => toggleSort('zone')}
              >
                Zone {sortIndicator('zone')}
              </th>
              <th className="px-5 py-3 text-left sm:px-6">Behaviour</th>
              <th
                className="cursor-pointer select-none px-5 py-3 text-left sm:px-6"
                onClick={() => toggleSort('time')}
              >
                Time in water {sortIndicator('time')}
              </th>
              <th className="px-5 py-3 text-left sm:px-6">Confidence</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((swimmer) => {
              const color = TRACK_COLORS[swimmer.track_id % TRACK_COLORS.length]
              const isFocused = focusedTrackId === swimmer.track_id
              return (
                <tr
                  key={swimmer.track_id}
                  onClick={() => onFocus?.(swimmer.track_id)}
                  className={`cursor-pointer transition-colors ${isFocused ? 'bg-cyan-900/30 ring-1 ring-cyan-400/40' : ''}`}
                >
                  <td className="px-5 py-3.5 font-mono text-xs font-semibold text-slate-100 sm:px-6 sm:text-sm">
                    <span className="mr-2 inline-block h-2 w-2 rounded-full align-middle" style={{ backgroundColor: color }} />
                    #{swimmer.track_id}
                  </td>
                  <td className="px-5 py-3.5 sm:px-6">
                    <div className="flex items-center gap-2">
                      <RiskScore score={swimmer.risk_score} level={swimmer.risk_level} />
                      <RiskBadge level={swimmer.risk_level} />
                    </div>
                  </td>
                  <td className="px-5 py-3.5 sm:px-6">
                    <ZoneBadge zone={swimmer.zone} />
                  </td>
                  <td className="px-5 py-3.5 sm:px-6 text-slate-200">
                    {(swimmer.behavior ?? '—').toString().replace(/_/g, ' ')}
                  </td>
                  <td className="px-5 py-3.5 font-mono tabular-nums text-slate-200 sm:px-6">
                    {formatTime(swimmer.time_in_water ?? 0)}
                  </td>
                  <td className="px-5 py-3.5 font-medium text-slate-300 sm:px-6">
                    {((swimmer.confidence ?? 0) * 100).toFixed(0)}%
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
