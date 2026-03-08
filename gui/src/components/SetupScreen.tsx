import { Zap, Rocket } from 'lucide-react'
import { ProgramEditor } from './ProgramEditor'

interface SetupScreenProps {
  onSetupComplete: () => void
}

export function SetupScreen({ onSetupComplete }: SetupScreenProps) {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 to-slate-800 flex flex-col items-center justify-center p-8">
      <div className="max-w-3xl w-full">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 mb-4">
            <Zap size={32} className="text-white" />
          </div>
          <h1 className="text-3xl font-bold bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent mb-2">
            AutoDev
          </h1>
          <p className="text-slate-400 text-sm max-w-md mx-auto">
            Describe what you want to build. AutoDev will decompose your goal into tasks
            and autonomously build, evaluate, and iterate on the software.
          </p>
        </div>

        {/* Editor */}
        <ProgramEditor setupMode onSaved={onSetupComplete} />

        {/* Skip option */}
        <div className="text-center mt-4">
          <button
            onClick={onSetupComplete}
            className="text-xs text-slate-500 hover:text-slate-400 underline underline-offset-2"
          >
            Skip setup and go to dashboard
          </button>
        </div>
      </div>
    </div>
  )
}
