import { useState } from 'react'
import { ChevronDown, ChevronRight, CheckCircle, XCircle, ArrowUp, ArrowDown } from 'lucide-react'
import type { IterationResult } from '../App'

interface IterationLogProps {
  history: IterationResult[]
}

export function IterationLog({ history }: IterationLogProps) {
  const [expandedRow, setExpandedRow] = useState<number | null>(null)

  const reversed = [...history].reverse()

  return (
    <div className="glass rounded-xl p-4">
      <h3 className="text-sm font-semibold text-slate-200 mb-3">Iteration Log</h3>

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-slate-400 border-b border-slate-700/50">
              <th className="text-left py-2 px-2 w-8"></th>
              <th className="text-left py-2 px-2">#</th>
              <th className="text-left py-2 px-2">Task</th>
              <th className="text-right py-2 px-2">Composite</th>
              <th className="text-right py-2 px-2">Func</th>
              <th className="text-right py-2 px-2">Visual</th>
              <th className="text-right py-2 px-2">Perf</th>
              <th className="text-right py-2 px-2">A11y</th>
              <th className="text-center py-2 px-2">Delta</th>
              <th className="text-center py-2 px-2">Kept</th>
            </tr>
          </thead>
          <tbody>
            {reversed.map((row, idx) => {
              const kept = String(row.kept) === 'True' || row.kept === true
              const composite = Number(row.composite) || 0
              const postComposite = row.post_improve_composite ? Number(row.post_improve_composite) : null
              const delta = postComposite != null ? postComposite - composite : null
              const iteration = Number(row.iteration)

              return (
                <tr key={idx}>
                  <td colSpan={10} className="p-0">
                    <div
                      className={`flex items-center border-b border-slate-700/30 hover:bg-slate-800/30 cursor-pointer ${expandedRow === iteration ? 'bg-slate-800/30' : ''}`}
                      onClick={() => setExpandedRow(expandedRow === iteration ? null : iteration)}
                    >
                      <div className="py-2 px-2 w-8">
                        {expandedRow === iteration ? <ChevronDown size={12} className="text-slate-500" /> : <ChevronRight size={12} className="text-slate-500" />}
                      </div>
                      <div className="py-2 px-2 text-slate-300 font-mono min-w-[40px]">{iteration}</div>
                      <div className="py-2 px-2 text-slate-400 flex-1 truncate">{row.task_id}</div>
                      <div className="py-2 px-2 text-right font-mono text-slate-200 min-w-[60px]">{composite.toFixed(3)}</div>
                      <div className="py-2 px-2 text-right font-mono text-slate-400 min-w-[50px]">{(Number(row.functionality) || 0).toFixed(2)}</div>
                      <div className="py-2 px-2 text-right font-mono text-slate-400 min-w-[50px]">{(Number(row.visual) || 0).toFixed(2)}</div>
                      <div className="py-2 px-2 text-right font-mono text-slate-400 min-w-[50px]">{(Number(row.performance) || 0).toFixed(2)}</div>
                      <div className="py-2 px-2 text-right font-mono text-slate-400 min-w-[50px]">{(Number(row.accessibility) || 0).toFixed(2)}</div>
                      <div className="py-2 px-2 text-center min-w-[60px]">
                        {delta != null && (
                          <span className={`inline-flex items-center gap-0.5 ${delta > 0 ? 'text-emerald-400' : delta < 0 ? 'text-rose-400' : 'text-slate-500'}`}>
                            {delta > 0 ? <ArrowUp size={10} /> : delta < 0 ? <ArrowDown size={10} /> : null}
                            {Math.abs(delta).toFixed(3)}
                          </span>
                        )}
                      </div>
                      <div className="py-2 px-2 text-center min-w-[50px]">
                        {kept
                          ? <CheckCircle size={14} className="text-emerald-400 inline" />
                          : <XCircle size={14} className="text-rose-400 inline" />
                        }
                      </div>
                    </div>

                    {expandedRow === iteration && (
                      <div className="px-10 py-3 bg-slate-800/20 border-b border-slate-700/30">
                        <p className="text-xs text-slate-400">{row.summary || 'No summary available'}</p>
                        {postComposite != null && (
                          <p className="text-xs text-slate-500 mt-1">
                            Pre-improve: {composite.toFixed(3)} → Post-improve: {postComposite.toFixed(3)}
                          </p>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>

        {history.length === 0 && (
          <div className="py-8 text-center text-sm text-slate-500">
            No iterations yet. Start the autonomous loop to see results.
          </div>
        )}
      </div>
    </div>
  )
}
