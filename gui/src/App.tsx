import { useState, useEffect } from 'react'
import { Dashboard } from './components/Dashboard'
import { SetupScreen } from './components/SetupScreen'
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
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null)

  const { lastEvent, connected } = useAutoDevSocket()

  // Fetch initial data and detect if setup is needed
  useEffect(() => {
    fetch(`${API}/status`).then(r => r.json()).then(setStatus).catch(() => {})
    fetch(`${API}/tasks`).then(r => r.json()).then(data => {
      setTasks(data)
      // Show setup screen if no tasks exist yet
      if (!data.tasks || data.tasks.length === 0) {
        // Also check if program.md still has the template goal
        fetch(`${API}/program`).then(r => r.json()).then(prog => {
          const isTemplate = (prog.content || '').includes('[describe your application here]')
          setNeedsSetup(isTemplate)
        }).catch(() => setNeedsSetup(false))
      } else {
        setNeedsSetup(false)
      }
    }).catch(() => setNeedsSetup(false))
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

  // Loading state
  if (needsSetup === null) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-900 to-slate-800 flex items-center justify-center">
        <div className="text-slate-500 text-sm">Loading...</div>
      </div>
    )
  }

  // Setup screen for first-time users
  if (needsSetup) {
    return (
      <SetupScreen onSetupComplete={() => {
        setNeedsSetup(false)
        // Refresh tasks in case decomposition happened
        fetch(`${API}/tasks`).then(r => r.json()).then(setTasks).catch(() => {})
      }} />
    )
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
