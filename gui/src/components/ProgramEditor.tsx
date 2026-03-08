import { useState, useEffect } from 'react'
import { Save, RotateCcw } from 'lucide-react'

const API = '/api'

export function ProgramEditor() {
  const [content, setContent] = useState('')
  const [saved, setSaved] = useState(true)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch(`${API}/program`)
      .then(r => r.json())
      .then(data => {
        setContent(data.content || '')
        setLoading(false)
      })
      .catch(() => setLoading(false))
  }, [])

  const handleSave = async () => {
    await fetch(`${API}/program`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
    })
    setSaved(true)
  }

  const handleReload = async () => {
    const data = await fetch(`${API}/program`).then(r => r.json())
    setContent(data.content || '')
    setSaved(true)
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
        <h3 className="text-sm font-semibold text-slate-200">
          program.md
          {!saved && <span className="ml-2 text-amber-400 text-xs">(unsaved changes)</span>}
        </h3>
        <div className="flex items-center gap-2">
          <button
            onClick={handleReload}
            className="flex items-center gap-1 px-2 py-1 rounded text-xs text-slate-400 hover:text-slate-200 hover:bg-slate-700/50"
          >
            <RotateCcw size={12} /> Reload
          </button>
          <button
            onClick={handleSave}
            disabled={saved}
            className="flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-xs text-white disabled:opacity-50"
          >
            <Save size={12} /> Save
          </button>
        </div>
      </div>

      <textarea
        value={content}
        onChange={e => { setContent(e.target.value); setSaved(false) }}
        className="w-full h-[400px] bg-slate-900/80 border border-slate-700 rounded-lg p-3 text-xs font-mono text-slate-300 focus:outline-none focus:border-slate-500 resize-none leading-relaxed"
        spellCheck={false}
      />

      <p className="mt-2 text-xs text-slate-500">
        Changes take effect on the next iteration. The orchestrator re-reads program.md at the start of each cycle.
      </p>
    </div>
  )
}
