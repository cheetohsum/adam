import { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine,
} from 'recharts'
import type { IterationResult } from '../App'

interface ScoreChartProps {
  history: IterationResult[]
}

const dimensions = [
  { key: 'composite', label: 'Composite', color: '#10b981' },
  { key: 'functionality', label: 'Functionality', color: '#3b82f6' },
  { key: 'visual', label: 'Visual', color: '#a855f7' },
  { key: 'performance', label: 'Performance', color: '#f59e0b' },
  { key: 'accessibility', label: 'Accessibility', color: '#ec4899' },
  { key: 'structure', label: 'Structure', color: '#06b6d4' },
  { key: 'errors', label: 'Errors', color: '#ef4444' },
]

export function ScoreChart({ history }: ScoreChartProps) {
  const [visible, setVisible] = useState<Record<string, boolean>>(
    Object.fromEntries(dimensions.map(d => [d.key, d.key === 'composite']))
  )

  const data = history.map(h => ({
    iteration: Number(h.iteration),
    composite: Number(h.composite) || 0,
    functionality: Number(h.functionality) || 0,
    visual: Number(h.visual) || 0,
    performance: Number(h.performance) || 0,
    accessibility: Number(h.accessibility) || 0,
    structure: Number(h.structure) || 0,
    errors: Number(h.errors) || 0,
    kept: String(h.kept) === 'True' || h.kept === true,
  }))

  const toggle = (key: string) => {
    setVisible(v => ({ ...v, [key]: !v[key] }))
  }

  return (
    <div className="glass rounded-xl p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-slate-200">Score History</h3>
        <div className="flex items-center gap-2 flex-wrap">
          {dimensions.map(d => (
            <button
              key={d.key}
              onClick={() => toggle(d.key)}
              className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs transition-all ${
                visible[d.key] ? 'bg-slate-700 text-slate-200' : 'text-slate-500 hover:text-slate-400'
              }`}
            >
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: d.color, opacity: visible[d.key] ? 1 : 0.3 }} />
              {d.label}
            </button>
          ))}
        </div>
      </div>

      {data.length > 0 ? (
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgb(51 65 85)" />
            <XAxis dataKey="iteration" stroke="rgb(100 116 139)" fontSize={11} />
            <YAxis domain={[0, 1]} stroke="rgb(100 116 139)" fontSize={11} />
            <Tooltip
              contentStyle={{ background: 'rgb(30 41 59)', border: '1px solid rgb(51 65 85)', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: 'rgb(148 163 184)' }}
            />
            <ReferenceLine y={0.7} stroke="rgb(71 85 105)" strokeDasharray="5 5" label={{ value: 'Pass', fill: 'rgb(100 116 139)', fontSize: 10 }} />
            {dimensions.filter(d => visible[d.key]).map(d => (
              <Line
                key={d.key}
                type="monotone"
                dataKey={d.key}
                stroke={d.color}
                strokeWidth={d.key === 'composite' ? 2.5 : 1.5}
                dot={(props: Record<string, unknown>) => {
                  const { cx, cy, index } = props as { cx: number; cy: number; index: number }
                  if (d.key !== 'composite') return <circle key={index} cx={cx} cy={cy} r={0} />
                  const entry = data[index as number]
                  const color = entry?.kept ? '#10b981' : '#ef4444'
                  return <circle key={index} cx={cx} cy={cy} r={4} fill={color} stroke={color} />
                }}
                activeDot={{ r: 5 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-[300px] flex items-center justify-center text-sm text-slate-500">
          No iteration data yet. Start the autonomous loop to see score progression.
        </div>
      )}
    </div>
  )
}
