import { useState } from 'react'
import { motion } from 'framer-motion'
import { ChevronDown, ChevronUp, Trash2, GripVertical } from 'lucide-react'
import type { Task } from '../App'

interface TaskCardProps {
  task: Task
  onDelete?: (id: string) => void
}

const priorityColors: Record<number, string> = {
  1: 'bg-rose-500',
  2: 'bg-amber-500',
  3: 'bg-blue-500',
  4: 'bg-slate-500',
  5: 'bg-slate-600',
}

export function TaskCard({ task, onDelete }: TaskCardProps) {
  const [expanded, setExpanded] = useState(false)

  const scorePercent = task.score != null ? Math.round(task.score * 100) : null
  const scoreColor = scorePercent != null
    ? scorePercent >= 70 ? 'text-emerald-400' : scorePercent >= 40 ? 'text-amber-400' : 'text-rose-400'
    : 'text-slate-500'

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className="glass rounded-lg p-3 cursor-pointer group"
    >
      <div className="flex items-start gap-2">
        <GripVertical size={14} className="text-slate-600 mt-0.5 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0" />

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className={`w-2 h-2 rounded-full flex-shrink-0 ${priorityColors[task.priority] || 'bg-slate-500'}`} />
            <span className="text-sm font-medium text-slate-200 truncate">{task.title}</span>
          </div>

          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span className="font-mono">{task.id}</span>
            {task.iteration != null && <span>iter #{task.iteration}</span>}
            {task.iteration_attempts > 0 && (
              <span>{task.iteration_attempts} attempt{task.iteration_attempts > 1 ? 's' : ''}</span>
            )}
          </div>
        </div>

        {/* Score circle */}
        {scorePercent != null && (
          <div className="flex-shrink-0 relative w-10 h-10">
            <svg className="w-10 h-10 -rotate-90" viewBox="0 0 36 36">
              <circle cx="18" cy="18" r="15" fill="none" stroke="rgb(51 65 85)" strokeWidth="3" />
              <circle
                cx="18" cy="18" r="15" fill="none"
                stroke="currentColor"
                strokeWidth="3"
                strokeDasharray={`${scorePercent * 0.942} 100`}
                className={scoreColor}
              />
            </svg>
            <span className={`absolute inset-0 flex items-center justify-center text-[10px] font-bold ${scoreColor}`}>
              {scorePercent}
            </span>
          </div>
        )}

        <button
          onClick={(e) => { e.stopPropagation(); setExpanded(!expanded) }}
          className="text-slate-500 hover:text-slate-300 flex-shrink-0"
        >
          {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        </button>
      </div>

      {expanded && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          className="mt-3 pt-3 border-t border-slate-700/50"
        >
          <p className="text-xs text-slate-400 leading-relaxed mb-2">{task.description}</p>

          {task.depends_on && task.depends_on.length > 0 && (
            <div className="text-xs text-slate-500">
              Depends on: {task.depends_on.join(', ')}
            </div>
          )}

          {onDelete && (
            <button
              onClick={(e) => { e.stopPropagation(); onDelete(task.id) }}
              className="mt-2 flex items-center gap-1 text-xs text-rose-400 hover:text-rose-300"
            >
              <Trash2 size={12} /> Remove
            </button>
          )}
        </motion.div>
      )}
    </motion.div>
  )
}
