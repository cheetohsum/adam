import { useState } from 'react'
import { Image, ChevronLeft, ChevronRight } from 'lucide-react'
import type { IterationResult } from '../App'

interface ScreenshotGalleryProps {
  history: IterationResult[]
}

export function ScreenshotGallery({ history }: ScreenshotGalleryProps) {
  const [selectedIteration, setSelectedIteration] = useState<number | null>(null)

  const iterations = history.map(h => Number(h.iteration))

  const navigate = (direction: 1 | -1) => {
    if (selectedIteration == null) return
    const idx = iterations.indexOf(selectedIteration) + direction
    if (idx >= 0 && idx < iterations.length) {
      setSelectedIteration(iterations[idx])
    }
  }

  return (
    <div className="glass rounded-xl p-4">
      <div className="flex items-center gap-2 mb-3">
        <Image size={14} className="text-slate-400" />
        <h3 className="text-sm font-semibold text-slate-200">Screenshots</h3>
      </div>

      {iterations.length === 0 ? (
        <div className="h-[200px] flex items-center justify-center text-xs text-slate-500">
          Screenshots will appear here after evaluations run.
        </div>
      ) : (
        <div>
          {/* Iteration selector */}
          <div className="flex items-center gap-2 mb-3">
            <button
              onClick={() => navigate(-1)}
              disabled={selectedIteration == null || iterations.indexOf(selectedIteration) <= 0}
              className="p-1 rounded text-slate-400 hover:text-slate-200 disabled:opacity-30"
            >
              <ChevronLeft size={14} />
            </button>
            <select
              value={selectedIteration ?? ''}
              onChange={e => setSelectedIteration(e.target.value ? Number(e.target.value) : null)}
              className="bg-slate-700/50 border border-slate-600 rounded px-2 py-1 text-xs text-slate-300"
            >
              <option value="">Select iteration</option>
              {iterations.map(i => (
                <option key={i} value={i}>Iteration {i}</option>
              ))}
            </select>
            <button
              onClick={() => navigate(1)}
              disabled={selectedIteration == null || iterations.indexOf(selectedIteration) >= iterations.length - 1}
              className="p-1 rounded text-slate-400 hover:text-slate-200 disabled:opacity-30"
            >
              <ChevronRight size={14} />
            </button>
          </div>

          {/* Screenshot area */}
          <div className="h-[160px] bg-slate-800/30 rounded-lg flex items-center justify-center">
            {selectedIteration != null ? (
              <div className="text-xs text-slate-500 text-center">
                <Image size={24} className="mx-auto mb-2 text-slate-600" />
                <p>Screenshot for iteration {selectedIteration}</p>
                <p className="text-slate-600 mt-1">Screenshots are stored in evaluation results</p>
              </div>
            ) : (
              <span className="text-xs text-slate-500">Select an iteration to view its screenshot</span>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
