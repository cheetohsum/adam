import { useState } from 'react'
import {
  LayoutDashboard, Kanban, BarChart3, Code2, Settings, Wifi, WifiOff,
  Zap, Trophy,
} from 'lucide-react'
import type { Status, TasksData, IterationResult } from '../App'
import type { WSEvent } from '../hooks/useAutoDevSocket'
import { KanbanBoard } from './KanbanBoard'
import { ScoreChart } from './ScoreChart'
import { IterationLog } from './IterationLog'
import { Controls } from './Controls'
import { AgentActivity } from './AgentActivity'
import { ProgramEditor } from './ProgramEditor'
import { WorkspacePreview } from './WorkspacePreview'
import { McpStatus } from './McpStatus'
import { ScreenshotGallery } from './ScreenshotGallery'

interface DashboardProps {
  status: Status
  tasks: TasksData
  history: IterationResult[]
  activeTab: string
  setActiveTab: (tab: string) => void
  connected: boolean
  lastEvent: WSEvent | null
  onStart: (maxIter: number) => void
  onStop: () => void
  onPause: () => void
  onResume: () => void
  onRefreshTasks: () => void
}

const tabs = [
  { id: 'kanban', label: 'Kanban', icon: Kanban },
  { id: 'metrics', label: 'Metrics', icon: BarChart3 },
  { id: 'workspace', label: 'Workspace', icon: Code2 },
  { id: 'settings', label: 'Settings', icon: Settings },
]

export function Dashboard({
  status, tasks, history, activeTab, setActiveTab,
  connected, lastEvent, onStart, onStop, onPause, onResume, onRefreshTasks,
}: DashboardProps) {
  return (
    <div className="flex h-screen bg-gradient-to-br from-slate-900 to-slate-800">
      {/* Sidebar */}
      <aside className="w-16 lg:w-56 flex-shrink-0 border-r border-slate-700/50 flex flex-col">
        <div className="p-3 lg:p-4 border-b border-slate-700/50">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center">
              <Zap size={18} className="text-white" />
            </div>
            <span className="hidden lg:block font-bold text-lg bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent">
              AutoDev
            </span>
          </div>
        </div>

        <nav className="flex-1 p-2">
          {tabs.map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg mb-1 transition-all ${
                activeTab === tab.id
                  ? 'bg-slate-700/60 text-emerald-400'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-700/30'
              }`}
            >
              <tab.icon size={20} />
              <span className="hidden lg:block text-sm">{tab.label}</span>
            </button>
          ))}
        </nav>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top bar */}
        <header className="h-14 border-b border-slate-700/50 flex items-center justify-between px-4 flex-shrink-0">
          <div className="flex items-center gap-4">
            {/* Run status pill */}
            <div className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium ${
              status.running
                ? status.paused
                  ? 'bg-amber-500/20 text-amber-400'
                  : 'bg-emerald-500/20 text-emerald-400'
                : 'bg-slate-600/30 text-slate-400'
            }`}>
              <span className={`w-1.5 h-1.5 rounded-full ${
                status.running
                  ? status.paused ? 'bg-amber-400' : 'bg-emerald-400 animate-pulse'
                  : 'bg-slate-500'
              }`} />
              {status.running ? (status.paused ? 'Paused' : 'Running') : 'Stopped'}
            </div>

            <span className="text-sm text-slate-400">
              Iteration <span className="text-slate-200 font-mono">{status.iteration}</span>
            </span>

            <div className="flex items-center gap-1.5 text-sm">
              <Trophy size={14} className="text-amber-400" />
              <span className="text-slate-400">Best:</span>
              <span className="text-amber-400 font-mono">{status.best_score.toFixed(3)}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Controls
              status={status}
              onStart={onStart}
              onStop={onStop}
              onPause={onPause}
              onResume={onResume}
            />
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              {connected
                ? <><Wifi size={14} className="text-emerald-400" /> <span className="text-emerald-400">Live</span></>
                : <><WifiOff size={14} className="text-rose-400" /> <span className="text-rose-400">Disconnected</span></>
              }
            </div>
          </div>
        </header>

        {/* Tab content */}
        <main className="flex-1 overflow-auto p-4">
          {activeTab === 'kanban' && (
            <div className="space-y-4">
              <KanbanBoard tasks={tasks} onRefresh={onRefreshTasks} />
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <AgentActivity lastEvent={lastEvent} />
                <ScreenshotGallery history={history} />
              </div>
            </div>
          )}

          {activeTab === 'metrics' && (
            <div className="space-y-4">
              <ScoreChart history={history} />
              <IterationLog history={history} />
            </div>
          )}

          {activeTab === 'workspace' && (
            <WorkspacePreview />
          )}

          {activeTab === 'settings' && (
            <div className="space-y-4">
              <ProgramEditor />
              <McpStatus />
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
