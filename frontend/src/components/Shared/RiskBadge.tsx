/**
 * RiskBadge / ZoneBadge — small, consistent severity & zone pills
 * Used across SwimmerList, FocusMode, alert UI so colours and labels never drift.
 */

import type { ReactNode } from 'react'

type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | string

const RISK_STYLE: Record<string, { bg: string; text: string; ring: string; label: string }> = {
  LOW: { bg: 'bg-emerald-500/15', text: 'text-emerald-300', ring: 'ring-emerald-500/35', label: 'Low' },
  MEDIUM: { bg: 'bg-amber-500/15', text: 'text-amber-300', ring: 'ring-amber-500/35', label: 'Medium' },
  HIGH: { bg: 'bg-red-500/20', text: 'text-red-300', ring: 'ring-red-500/45', label: 'High' },
  CRITICAL: { bg: 'bg-red-600/30', text: 'text-red-100', ring: 'ring-red-500/70', label: 'Critical' },
}

const ZONE_STYLE: Record<string, { bg: string; text: string; ring: string }> = {
  SAFE: { bg: 'bg-emerald-500/12', text: 'text-emerald-200', ring: 'ring-emerald-400/30' },
  CAUTION: { bg: 'bg-amber-500/12', text: 'text-amber-200', ring: 'ring-amber-400/35' },
  DANGER: { bg: 'bg-red-500/15', text: 'text-red-200', ring: 'ring-red-400/40' },
}

function Pill({
  children,
  bg,
  text,
  ring,
}: {
  children: ReactNode
  bg: string
  text: string
  ring: string
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${bg} ${text} ring-1 ${ring}`}
    >
      {children}
    </span>
  )
}

export function RiskBadge({ level }: { level?: RiskLevel | null }) {
  const key = (level ?? 'LOW').toUpperCase()
  const style = RISK_STYLE[key] ?? RISK_STYLE.LOW
  return (
    <Pill bg={style.bg} text={style.text} ring={style.ring}>
      {style.label.toUpperCase()}
    </Pill>
  )
}

export function ZoneBadge({ zone }: { zone?: string | null }) {
  const key = (zone ?? 'SAFE').toUpperCase()
  const style = ZONE_STYLE[key] ?? ZONE_STYLE.SAFE
  return (
    <Pill bg={style.bg} text={style.text} ring={style.ring}>
      {key}
    </Pill>
  )
}

export function RiskScore({ score, level }: { score?: number | null; level?: RiskLevel | null }) {
  const key = (level ?? 'LOW').toUpperCase()
  const colour =
    key === 'CRITICAL' ? 'text-red-300'
      : key === 'HIGH' ? 'text-red-400'
      : key === 'MEDIUM' ? 'text-amber-300'
      : 'text-emerald-300'
  return (
    <span className={`font-mono font-semibold tabular-nums ${colour}`}>
      {Math.round(score ?? 0)}
    </span>
  )
}
