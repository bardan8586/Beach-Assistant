import { useMemo, useState } from 'react'
import type { FrameResult } from '../../types/frameResult'

interface Props {
  frames: FrameResult[]
  current: FrameResult | null
}

export default function TrackIntelligence({ frames, current }: Props) {
  const [chosen, setChosen] = useState<number | null>(null)
  const tracks = current?.swimmers ?? []
  const active = tracks.find(t => t.track_id === chosen) ?? [...tracks].sort((a,b) => b.risk_score-a.risk_score)[0]
  const trackId = active?.track_id
  const points = useMemo(() => {
    if (trackId == null || !current) return []
    return frames.filter(f => f.timestamp_ms <= current.timestamp_ms && f.timestamp_ms >= current.timestamp_ms - 8000)
      .flatMap(f => {
        const t = f.swimmers.find(s => s.track_id === trackId)
        return t ? [{ ms: f.timestamp_ms, risk: t.risk_score, confidence: t.confidence * 100 }] : []
      })
      .sort((a,b) => a.ms-b.ms)
  }, [frames, current, trackId])
  const end = current?.timestamp_ms ?? 0
  const start = Math.max(0, end - 8000)
  const x = (ms: number) => 36 + (ms-start)/Math.max(1000,end-start)*430
  const y = (v: number) => 114 - Math.max(0,Math.min(100,v))*0.91
  const lines = (field: 'risk' | 'confidence') => points.slice(1).map((p,i) => {
    const prev = points[i]
    return p.ms-prev.ms <= 750 ? <line key={i} x1={x(prev.ms)} y1={y(prev[field])} x2={x(p.ms)} y2={y(p[field])} /> : null
  })
  return (
    <section className="panel panel-pad" aria-label="Track intelligence" style={{marginTop:12}}>
      <div className="row">
        <div><p className="kicker">Observed intelligence / 08s</p><h3>Track evidence</h3></div>
        {active && <select aria-label="Choose observed track" value={active.track_id} onChange={e=>setChosen(Number(e.target.value))} style={{background:'transparent',color:'inherit',padding:8,border:'1px solid var(--line)',borderRadius:8}}>
          {tracks.map(t=><option key={t.track_id} value={t.track_id} style={{color:'#0f172a'}}>Track #{t.track_id}</option>)}
        </select>}
      </div>
      {!active ? <p className="meta">No current detection. Evidence appears when a tracked person is visible in the analysed frame.</p> : <>
        <div style={{display:'grid',gridTemplateColumns:'repeat(3,minmax(0,1fr))',gap:8,margin:'12px 0'}}>
          {[
            ['Risk index',Math.round(active.risk_score)+'/100'],
            ['Detection confidence',Math.round(active.confidence*100)+'%'],
            ['Image-plane motion',active.velocity == null ? '—' : active.velocity.toFixed(1)+' px/s'],
          ].map(([label,value])=><div className="count" key={label}><span>{label}</span><b style={{fontSize:'clamp(14px,2vw,21px)'}}>{value}</b></div>)}
        </div>
        <svg viewBox="0 0 484 144" role="img" aria-label="Risk index and detection confidence over recent observed frames" style={{width:'100%',display:'block'}}>
          {[0,25,50,75,100].map(v=><g key={v}><line x1="36" x2="466" y1={y(v)} y2={y(v)} stroke="currentColor" opacity=".12"/><text x="29" y={y(v)+3} fontSize="9" fill="currentColor" textAnchor="end" opacity=".7">{v}</text></g>)}
          <g stroke="#f59e0b" strokeWidth="2.5">{lines('risk')}</g>
          <g stroke="#38bdf8" strokeWidth="2">{lines('confidence')}</g>
          {points.map((p,i)=><g key={i}><circle cx={x(p.ms)} cy={y(p.risk)} r="1.7" fill="#f59e0b"/><circle cx={x(p.ms)} cy={y(p.confidence)} r="1.5" fill="#38bdf8"/></g>)}
          <text x="36" y="133" fill="currentColor" fontSize="10">{(start/1000).toFixed(1)}s</text><text x="466" y="133" textAnchor="end" fill="currentColor" fontSize="10">{(end/1000).toFixed(1)}s</text>
        </svg>
        <div className="row" style={{flexWrap:'wrap'}}><span className="meta" style={{color:'#f59e0b'}}>● Heuristic risk index</span><span className="meta" style={{color:'#38bdf8'}}>● Detector confidence</span><span className="meta">{points.length} observations</span></div>
        <p className="meta" style={{marginTop:8}}>Gaps are missing observations, not zero risk. Confidence is not the probability of drowning.</p>
      </>}
    </section>
  )
}
