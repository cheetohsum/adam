import { useState, useEffect, useCallback } from 'react'
import { Save, RotateCcw, Wand2 } from 'lucide-react'
import Editor from '@monaco-editor/react'

const API = '/api'

interface ProgramEditorProps {
  /** If true, shows a prominent "save & decompose" CTA instead of just save */
  setupMode?: boolean
  onSaved?: () => void
}

export function ProgramEditor({ setupMode, onSaved }: ProgramEditorProps) {
  const [content, setContent] = useState('')
  const [saved, setSaved] = useState(true)
  const [loading, setLoading] = useState(true)
  const [decomposing, setDecomposing] = useState(false)

  useEffect(() => {
    fetch(`${API}/program`)
      .then(r => r.json())
      .then(data => {
        setContent(data.content || '')
        setLoading(false)
      })
      .catch(() => setLoading(false))
  }, [])

  const handleSave = useCallback(async () => {
    await fetch(`${API}/program`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
    })
    setSaved(true)
    onSaved?.()
  }, [content, onSaved])

  const handleReload = async () => {
    const data = await fetch(`${API}/program`).then(r => r.json())
    setContent(data.content || '')
    setSaved(true)
  }

  const handleSaveAndDecompose = async () => {
    await handleSave()
    setDecomposing(true)
    try {
      await fetch(`${API}/tasks/decompose`, { method: 'POST' })
    } finally {
      setDecomposing(false)
      onSaved?.()
    }
  }

  if (loading) {
    return (
      <div className="glass rounded-xl p-4">
        <div className="h-[400px] flex items-center justify-center text-sm text-slate-500">
          Loading program.md...
        </div>
      </div>
    )
  }

  return (
    <div className="glass rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-200">
            program.md
            {!saved && <span className="ml-2 text-amber-400 text-xs">(unsaved)</span>}
          </h3>
          {setupMode && (
            <p className="text-xs text-slate-400 mt-0.5">
              Describe what you want to build, set requirements, and configure evaluation weights.
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleReload}
            className="flex items-center gap-1 px-2 py-1 rounded text-xs text-slate-400 hover:text-slate-200 hover:bg-slate-700/50"
          >
            <RotateCcw size={12} /> Reload
          </button>
          {setupMode ? (
            <button
              onClick={handleSaveAndDecompose}
              disabled={saved && !decomposing}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs text-white font-medium disabled:opacity-50"
            >
              <Wand2 size={14} />
              {decomposing ? 'Decomposing...' : 'Save & Decompose Tasks'}
            </button>
          ) : (
            <button
              onClick={handleSave}
              disabled={saved}
              className="flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-xs text-white disabled:opacity-50"
            >
              <Save size={12} /> Save
            </button>
          )}
        </div>
      </div>

      <div className="rounded-lg overflow-hidden border border-slate-700">
        <Editor
          height={setupMode ? '500px' : '400px'}
          defaultLanguage="markdown"
          value={content}
          onChange={(value) => { setContent(value || ''); setSaved(false) }}
          theme="vs-dark"
          options={{
            minimap: { enabled: false },
            fontSize: 13,
            lineNumbers: 'on',
            wordWrap: 'on',
            scrollBeyondLastLine: false,
            padding: { top: 12, bottom: 12 },
            renderLineHighlight: 'gutter',
            overviewRulerLanes: 0,
            hideCursorInOverviewRuler: true,
            scrollbar: { verticalScrollbarSize: 6 },
          }}
        />
      </div>

      <p className="mt-2 text-xs text-slate-500">
        {setupMode
          ? 'Fill in your goal and requirements, then click "Save & Decompose Tasks" to generate a task plan.'
          : 'Changes take effect on the next iteration. The orchestrator re-reads program.md at the start of each cycle.'
        }
      </p>
    </div>
  )
}
