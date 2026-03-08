import { useState, useEffect } from 'react'
import { Dashboard } from './components/Dashboard'
import { useAutoDevSocket } from './hooks/useAutoDevSocket'

export interface Task {
  id: string
  title: string
  description: string
  priority: number
  depends_on: string[]
  status: string
  score: number | null
  iteration_attempts: number
  iteration?: number
}

export interface TasksData {
  tasks: Task[]
  task_history: Array<{ task_id: string; action: string; timestamp?: string; score?: number; iteration?: number }>
}

export interface IterationResult {
  iteration: number
  timestamp: string
  task_id: string
  composite: number
  functionality: number
  visual: number
  performance: number
  accessibility: number
  structure: number
  errors: number
  post_improve_composite: number | string
  kept: boolean | string
  summary: string
}

export interface Status {
  running: boolean
  paused: boolean
  iteration: number
  best_score: number
  task_counts: {
    total: number
    backlog: number
    in_progress: number
    done: number
    blocked: number
  }
}

const API = '/api'

function App() {
  const [status, setStatus] = useState<Status>({
    running: false,
    paused: false,
    iteration: 0,
    best_score: 0,
    task_counts: { total: 0, backlog: 0, in_progress: 0, done: 0, blocked: 0 },
  })
  const [tasks, setTasks] = useState<TasksData>({ tasks: [], task_history: [] })
  const [history, setHistory] = useState<IterationResult[]>([])
  const [activeTab, setActiveTab] = useState<string>('kanban')

  const { lastEvent, connected } = useAutoDevSocket()

  // Fetch initial data
  useEffect(() => {
    fetch(`${API}/status`).then(r => r.json()).then(setStatus).catch(() => {})
    fetch(`${API}/tasks`).then(r => r.json()).then(setTasks).catch(() => {})
    fetch(`${API}/history`).then(r => r.json()).then(setHistory).catch(() => {})
  }, [])

  // Handle WebSocket events
  useEffect(() => {
    if (!lastEvent) return

    switch (lastEvent.type) {
      case 'iteration_complete':
        fetch(`${API}/status`).then(r => r.json()).then(setStatus).catch(() => {})
        fetch(`${API}/history`).then(r => r.json()).then(setHistory).catch(() => {})
        break
      case 'task_state_change':
        fetch(`${API}/tasks`).then(r => r.json()).then(setTasks).catch(() => {})
        break
    }
  }, [lastEvent])

  const handleStart = async (maxIterations: number = 100) => {
    await fetch(`${API}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ max_iterations: maxIterations }),
    })
    setStatus(s => ({ ...s, running: true }))
  }

  const handleStop = async () => {
    await fetch(`${API}/stop`, { method: 'POST' })
    setStatus(s => ({ ...s, running: false }))
  }

  const handlePause = async () => {
    await fetch(`${API}/pause`, { method: 'POST' })
    setStatus(s => ({ ...s, paused: true }))
  }

  const handleResume = async () => {
    await fetch(`${API}/resume`, { method: 'POST' })
    setStatus(s => ({ ...s, paused: false }))
  }

  const refreshTasks = async () => {
    const data = await fetch(`${API}/tasks`).then(r => r.json())
    setTasks(data)
  }

  return (
    <Dashboard
      status={status}
      tasks={tasks}
      history={history}
      activeTab={activeTab}
      setActiveTab={setActiveTab}
      connected={connected}
      lastEvent={lastEvent}
      onStart={handleStart}
      onStop={handleStop}
      onPause={handlePause}
      onResume={handleResume}
      onRefreshTasks={refreshTasks}
    />
  )
}

export default App
