import { useState, useEffect } from 'react'
import { Folder, File, ChevronRight, ChevronDown, Eye, Code } from 'lucide-react'

const API = '/api'

interface FileNode {
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  children?: FileNode[]
}

export function WorkspacePreview() {
  const [files, setFiles] = useState<FileNode[]>([])
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [fileContent, setFileContent] = useState<string>('')
  const [viewMode, setViewMode] = useState<'code' | 'preview'>('code')
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(new Set())

  useEffect(() => {
    fetch(`${API}/workspace/files`)
      .then(r => r.json())
      .then(data => setFiles(data.files || []))
      .catch(() => {})
  }, [])

  const loadFile = async (path: string) => {
    setSelectedFile(path)
    const data = await fetch(`${API}/workspace/file?path=${encodeURIComponent(path)}`).then(r => r.json())
    setFileContent(data.content || '')
  }

  const toggleDir = (path: string) => {
    setExpandedDirs(prev => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }

  const renderTree = (nodes: FileNode[], depth: number = 0) => (
    <div style={{ paddingLeft: depth * 12 }}>
      {nodes.map(node => (
        <div key={node.path}>
          {node.type === 'directory' ? (
            <>
              <button
                onClick={() => toggleDir(node.path)}
                className="flex items-center gap-1.5 w-full px-1.5 py-0.5 text-xs text-slate-400 hover:text-slate-200 hover:bg-slate-700/30 rounded"
              >
                {expandedDirs.has(node.path) ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                <Folder size={12} className="text-amber-400" />
                {node.name}
              </button>
              {expandedDirs.has(node.path) && node.children && renderTree(node.children, depth + 1)}
            </>
          ) : (
            <button
              onClick={() => loadFile(node.path)}
              className={`flex items-center gap-1.5 w-full px-1.5 py-0.5 text-xs rounded ${
                selectedFile === node.path
                  ? 'text-emerald-400 bg-slate-700/50'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-700/30'
              }`}
            >
              <span className="w-3" />
              <File size={12} />
              {node.name}
            </button>
          )}
        </div>
      ))}
    </div>
  )

  return (
    <div className="glass rounded-xl overflow-hidden">
      <div className="flex h-[600px]">
        {/* File tree */}
        <div className="w-56 border-r border-slate-700/50 overflow-y-auto p-2 flex-shrink-0">
          <div className="text-xs font-medium text-slate-400 mb-2 px-1.5">Workspace</div>
          {files.length > 0 ? renderTree(files) : (
            <div className="text-xs text-slate-500 px-1.5 py-4">Empty workspace</div>
          )}
        </div>

        {/* Content area */}
        <div className="flex-1 flex flex-col">
          {selectedFile && (
            <div className="flex items-center justify-between px-3 py-1.5 border-b border-slate-700/50">
              <span className="text-xs text-slate-400 font-mono">{selectedFile}</span>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setViewMode('code')}
                  className={`p-1 rounded ${viewMode === 'code' ? 'text-slate-200 bg-slate-700/50' : 'text-slate-500'}`}
                >
                  <Code size={14} />
                </button>
                <button
                  onClick={() => setViewMode('preview')}
                  className={`p-1 rounded ${viewMode === 'preview' ? 'text-slate-200 bg-slate-700/50' : 'text-slate-500'}`}
                >
                  <Eye size={14} />
                </button>
              </div>
            </div>
          )}

          <div className="flex-1 overflow-auto">
            {selectedFile ? (
              viewMode === 'code' ? (
                <pre className="p-3 text-xs font-mono text-slate-300 leading-relaxed whitespace-pre-wrap">
                  {fileContent}
                </pre>
              ) : (
                <iframe
                  srcDoc={fileContent}
                  className="w-full h-full bg-white"
                  title="Preview"
                  sandbox="allow-scripts"
                />
              )
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                Select a file to view
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
