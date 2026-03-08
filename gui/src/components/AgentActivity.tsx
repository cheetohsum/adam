import { useState, useEffect, useRef } from 'react'
import { Terminal, Wrench, Eye } from 'lucide-react'
import type { WSEvent } from '../hooks/useAutoDevSocket'

interface AgentActivityProps {
  lastEvent: WSEvent | null
}

interface ActivityEntry {
  id: number
  timestamp: string
  phase: string
  summary: string
}

let nextId = 0

export function AgentActivity({ lastEvent }: AgentActivityProps) {
  const [entries, setEntries] = useState<ActivityEntry[]>([])
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!lastEvent) return
    if (lastEvent.type === 'agent_activity' || lastEvent.type === 'iteration_start' || lastEvent.type === 'iteration_complete') {
      const data = lastEvent.data as Record<string, string | number>
      setEntries(prev => {
        const entry: ActivityEntry = {
          id: nextId++,
          timestamp: new Date().toLocaleTimeString(),
          phase: String(data.phase || lastEvent.type),
          summary: String(data.summary || data.task_title || `Iteration ${data.iteration}`),
        }
        return [...prev.slice(-50), entry]
      })
    }
  }, [lastEvent])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [entries])

  const phaseIcon = (phase: string) => {
    switch (phase) {
      case 'develop': return <Wrench size={12} className="text-blue-400" />
      case 'improve': return <Wrench size={12} className="text-purple-400" />
      case 'evaluation_result': return <Eye size={12} className="text-amber-400" />
      default: return <Terminal size={12} className="text-slate-400" />
    }
  }

  const phaseColor = (phase: string) => {
    switch (phase) {
      case 'develop': return 'text-blue-400'
      case 'improve': return 'text-purple-400'
      case 'iteration_start': return 'text-emerald-400'
      case 'iteration_complete': return 'text-emerald-400'
      default: return 'text-slate-400'
    }
  }

  return (
    <div className="glass rounded-xl p-4">
      <div className="flex items-center gap-2 mb-3">
        <Terminal size={14} className="text-slate-400" />
        <h3 className="text-sm font-semibold text-slate-200">Agent Activity</h3>
      </div>

      <div ref={scrollRef} className="h-[200px] overflow-y-auto space-y-1 font-mono text-xs">
        {entries.length === 0 ? (
          <div className="h-full flex items-center justify-center text-slate-500">
            Waiting for agent activity...
          </div>
        ) : (
          entries.map(entry => (
            <div key={entry.id} className="flex items-start gap-2 py-0.5">
              <span className="text-slate-600 flex-shrink-0">{entry.timestamp}</span>
              {phaseIcon(entry.phase)}
              <span className={`flex-shrink-0 ${phaseColor(entry.phase)}`}>
                [{entry.phase}]
              </span>
              <span className="text-slate-400 truncate">{entry.summary}</span>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
