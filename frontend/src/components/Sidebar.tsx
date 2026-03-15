import { Plus, Trash2, Image } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { SessionSummary } from '../types'

interface Props {
  sessions: SessionSummary[]
  activeId: string | null
  onSelect: (id: string) => void
  onCreate: () => void
  onDelete: (id: string) => void
}

export default function Sidebar({ sessions, activeId, onSelect, onCreate, onDelete }: Props) {
  return (
    <div className="w-64 bg-gray-800 h-screen flex flex-col border-r border-gray-700">
      <div className="p-4 flex items-center justify-between border-b border-gray-700">
        <h1 className="text-lg font-bold font-mono">Manimator</h1>
        <Link to="/gallery" className="text-gray-400 hover:text-white" title="Gallery">
          <Image className="h-5 w-5" />
        </Link>
      </div>
      <button
        onClick={onCreate}
        className="m-3 p-2 border border-gray-600 rounded-md text-sm flex items-center gap-2 hover:bg-gray-700 transition-colors"
      >
        <Plus className="h-4 w-4" /> New Session
      </button>
      <div className="flex-1 overflow-y-auto">
        {sessions.map((s) => (
          <div
            key={s.id}
            onClick={() => onSelect(s.id)}
            className={`px-4 py-3 cursor-pointer flex items-center justify-between group hover:bg-gray-700 ${
              s.id === activeId ? 'bg-gray-700' : ''
            }`}
          >
            <span className="truncate text-sm">{s.title || 'Untitled'}</span>
            <button
              onClick={(e) => { e.stopPropagation(); onDelete(s.id) }}
              className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-400"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
