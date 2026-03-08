import { useState, useEffect } from 'react'
import { Plug, ChevronDown, ChevronRight } from 'lucide-react'

const API = '/api'

interface McpServer {
  name: string
  command: string
  args: string[]
}

export function McpStatus() {
  const [servers, setServers] = useState<McpServer[]>([])
  const [expanded, setExpanded] = useState<string | null>(null)

  useEffect(() => {
    fetch(`${API}/mcp/servers`)
      .then(r => r.json())
      .then(data => setServers(data.servers || []))
      .catch(() => {})
  }, [])

  return (
    <div className="glass rounded-xl p-4">
      <div className="flex items-center gap-2 mb-3">
        <Plug size={14} className="text-slate-400" />
        <h3 className="text-sm font-semibold text-slate-200">MCP Servers</h3>
        <span className="text-xs text-slate-500 bg-slate-700/50 px-1.5 rounded">{servers.length}</span>
      </div>

      {servers.length === 0 ? (
        <p className="text-xs text-slate-500">No MCP servers configured. Add servers in program.md.</p>
      ) : (
        <div className="space-y-2">
          {servers.map(server => (
            <div key={server.name} className="bg-slate-800/50 rounded-lg">
              <button
                onClick={() => setExpanded(expanded === server.name ? null : server.name)}
                className="w-full flex items-center gap-2 p-2.5"
              >
                <span className="w-2 h-2 rounded-full bg-slate-500" />
                <span className="text-sm font-medium text-slate-300">{server.name}</span>
                <div className="flex-1" />
                {expanded === server.name ? <ChevronDown size={14} className="text-slate-500" /> : <ChevronRight size={14} className="text-slate-500" />}
              </button>
              {expanded === server.name && (
                <div className="px-2.5 pb-2.5 border-t border-slate-700/50 pt-2">
                  <div className="text-xs text-slate-400 font-mono">
                    {server.command} {server.args.join(' ')}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
