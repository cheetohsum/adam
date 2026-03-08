import { useState } from 'react'
import { Play, Square, Pause, RotateCcw } from 'lucide-react'
import type { Status } from '../App'

interface ControlsProps {
  status: Status
  onStart: (maxIter: number) => void
  onStop: () => void
  onPause: () => void
  onResume: () => void
}

export function Controls({ status, onStart, onStop, onPause, onResume }: ControlsProps) {
  const [maxIterations, setMaxIterations] = useState(100)

  return (
    <div className="flex items-center gap-2">
      <input
        type="number"
        value={maxIterations}
        onChange={e => setMaxIterations(Number(e.target.value))}
        className="w-16 bg-slate-700/50 border border-slate-600 rounded px-2 py-1 text-xs text-slate-300 text-center"
        min={1}
        max={1000}
        title="Max iterations"
      />

      {!status.running ? (
        <button
          onClick={() => onStart(maxIterations)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium transition-colors"
        >
          <Play size={14} /> Start
        </button>
      ) : status.paused ? (
        <button
          onClick={onResume}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-medium transition-colors"
        >
          <RotateCcw size={14} /> Resume
        </button>
      ) : (
        <button
          onClick={onPause}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-medium transition-colors"
        >
          <Pause size={14} /> Pause
        </button>
      )}

      {status.running && (
        <button
          onClick={onStop}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-medium transition-colors"
        >
          <Square size={14} /> Stop
        </button>
      )}
    </div>
  )
}
