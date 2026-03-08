import { Search, Plus } from 'lucide-react'
import { AnimatePresence } from 'framer-motion'
import type { TasksData } from '../App'
import { useKanban, type KanbanColumn } from '../hooks/useKanban'
import { TaskCard } from './TaskCard'
import { useState } from 'react'

interface KanbanBoardProps {
  tasks: TasksData
  onRefresh: () => void
}

const columnConfig: Record<KanbanColumn, { label: string; color: string }> = {
  backlog: { label: 'Backlog', color: 'bg-slate-500' },
  in_progress: { label: 'In Progress', color: 'bg-blue-500' },
  evaluating: { label: 'Evaluating', color: 'bg-amber-500' },
  improving: { label: 'Improving', color: 'bg-purple-500' },
  done: { label: 'Done', color: 'bg-emerald-500' },
  blocked: { label: 'Blocked', color: 'bg-rose-500' },
}

export function KanbanBoard({ tasks, onRefresh }: KanbanBoardProps) {
  const { columns, getColumnTasks, moveTask, addTask, deleteTask, searchFilter, setSearchFilter } = useKanban(tasks, onRefresh)
  const [showAddForm, setShowAddForm] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [newDesc, setNewDesc] = useState('')

  const totalTasks = tasks.tasks.length
  const doneTasks = tasks.tasks.filter(t => t.status === 'done').length
  const progress = totalTasks > 0 ? (doneTasks / totalTasks) * 100 : 0

  const handleAdd = () => {
    if (newTitle.trim()) {
      addTask(newTitle.trim(), newDesc.trim(), 3)
      setNewTitle('')
      setNewDesc('')
      setShowAddForm(false)
    }
  }

  return (
    <div>
      {/* Progress bar */}
      <div className="mb-4">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-xs text-slate-400">{doneTasks} / {totalTasks} tasks complete</span>
          <span className="text-xs text-emerald-400 font-mono">{progress.toFixed(0)}%</span>
        </div>
        <div className="h-1.5 bg-slate-700 rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-emerald-500 to-teal-400 rounded-full transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* Search + Add */}
      <div className="flex items-center gap-2 mb-4">
        <div className="relative flex-1 max-w-xs">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="Filter tasks..."
            value={searchFilter}
            onChange={e => setSearchFilter(e.target.value)}
            className="w-full pl-8 pr-3 py-1.5 bg-slate-800/50 border border-slate-700 rounded-lg text-xs text-slate-300 placeholder-slate-500 focus:outline-none focus:border-slate-500"
          />
        </div>
        <button
          onClick={() => setShowAddForm(!showAddForm)}
          className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-700/50 hover:bg-slate-700 text-xs text-slate-300 transition-colors"
        >
          <Plus size={14} /> Add Task
        </button>
      </div>

      {/* Add form */}
      {showAddForm && (
        <div className="glass rounded-lg p-3 mb-4 flex gap-2">
          <input
            type="text"
            placeholder="Task title"
            value={newTitle}
            onChange={e => setNewTitle(e.target.value)}
            className="flex-1 bg-slate-800/50 border border-slate-700 rounded px-2 py-1 text-xs text-slate-300"
            onKeyDown={e => e.key === 'Enter' && handleAdd()}
          />
          <input
            type="text"
            placeholder="Description"
            value={newDesc}
            onChange={e => setNewDesc(e.target.value)}
            className="flex-1 bg-slate-800/50 border border-slate-700 rounded px-2 py-1 text-xs text-slate-300"
            onKeyDown={e => e.key === 'Enter' && handleAdd()}
          />
          <button onClick={handleAdd} className="px-3 py-1 bg-emerald-600 hover:bg-emerald-500 rounded text-xs text-white">
            Add
          </button>
        </div>
      )}

      {/* Columns */}
      <div className="grid grid-cols-6 gap-3 min-h-[400px]">
        {columns.map(col => {
          const config = columnConfig[col]
          const colTasks = getColumnTasks(col)
          return (
            <div
              key={col}
              className="bg-slate-800/30 rounded-xl p-2"
              onDragOver={e => e.preventDefault()}
              onDrop={e => {
                const taskId = e.dataTransfer.getData('taskId')
                if (taskId) moveTask(taskId, col)
              }}
            >
              <div className="flex items-center gap-2 mb-3 px-1">
                <span className={`w-2 h-2 rounded-full ${config.color}`} />
                <span className="text-xs font-medium text-slate-300">{config.label}</span>
                <span className="ml-auto text-xs text-slate-500 bg-slate-700/50 px-1.5 rounded">
                  {colTasks.length}
                </span>
              </div>

              <div className="space-y-2">
                <AnimatePresence>
                  {colTasks.map(task => (
                    <div
                      key={task.id}
                      draggable
                      onDragStart={e => e.dataTransfer.setData('taskId', task.id)}
                    >
                      <TaskCard task={task} onDelete={deleteTask} />
                    </div>
                  ))}
                </AnimatePresence>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
