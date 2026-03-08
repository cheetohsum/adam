import { useState } from 'react'
import { Wand2, GripVertical, Trash2, Plus, Check } from 'lucide-react'
import type { Task } from '../App'

interface GoalDecomposerProps {
  tasks: Task[]
  onApprove: (tasks: Task[]) => void
  onDecompose: () => void
}

const API = '/api'

export function GoalDecomposer({ tasks: initialTasks, onApprove, onDecompose }: GoalDecomposerProps) {
  const [tasks, setTasks] = useState<Task[]>(initialTasks)
  const [loading, setLoading] = useState(false)

  const handleDecompose = async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API}/tasks/decompose`, { method: 'POST' })
      const data = await res.json()
      setTasks(data.tasks)
    } finally {
      setLoading(false)
    }
  }

  const updateTask = (id: string, updates: Partial<Task>) => {
    setTasks(tasks.map(t => t.id === id ? { ...t, ...updates } : t))
  }

  const removeTask = (id: string) => {
    setTasks(tasks.filter(t => t.id !== id))
  }

  const addTask = () => {
    const maxId = Math.max(0, ...tasks.map(t => parseInt(t.id.split('-')[1]) || 0))
    setTasks([...tasks, {
      id: `task-${maxId + 1}`,
      title: 'New task',
      description: '',
      priority: 3,
      depends_on: [],
      status: 'backlog',
      score: null,
      iteration_attempts: 0,
    }])
  }

  return (
    <div className="glass rounded-xl p-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-slate-200">Task Decomposition</h2>
        <button
          onClick={handleDecompose}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium disabled:opacity-50"
        >
          <Wand2 size={14} /> {loading ? 'Decomposing...' : 'Re-decompose'}
        </button>
      </div>

      <div className="space-y-2 mb-4">
        {tasks.map(task => (
          <div key={task.id} className="flex items-start gap-2 bg-slate-800/50 rounded-lg p-3">
            <GripVertical size={14} className="text-slate-600 mt-2 cursor-grab" />
            <div className="flex-1 space-y-1.5">
              <input
                value={task.title}
                onChange={e => updateTask(task.id, { title: e.target.value })}
                className="w-full bg-transparent text-sm text-slate-200 font-medium focus:outline-none"
              />
              <textarea
                value={task.description}
                onChange={e => updateTask(task.id, { description: e.target.value })}
                rows={2}
                className="w-full bg-slate-700/30 rounded px-2 py-1 text-xs text-slate-400 focus:outline-none resize-none"
              />
            </div>
            <select
              value={task.priority}
              onChange={e => updateTask(task.id, { priority: Number(e.target.value) })}
              className="bg-slate-700/50 border border-slate-600 rounded px-1.5 py-1 text-xs text-slate-300"
            >
              {[1,2,3,4,5].map(p => <option key={p} value={p}>P{p}</option>)}
            </select>
            <button onClick={() => removeTask(task.id)} className="text-slate-500 hover:text-rose-400 mt-1">
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>

      <div className="flex items-center gap-2">
        <button onClick={addTask} className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200">
          <Plus size={14} /> Add task
        </button>
        <div className="flex-1" />
        <button
          onClick={() => onApprove(tasks)}
          className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium"
        >
          <Check size={16} /> Approve & Start
        </button>
      </div>
    </div>
  )
}
