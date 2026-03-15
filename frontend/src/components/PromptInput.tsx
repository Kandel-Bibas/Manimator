import { Send, X } from 'lucide-react'
import { useState } from 'react'

interface Props {
  onSubmit: (message: string) => void
  onCancel?: () => void
  isGenerating: boolean
}

export default function PromptInput({ onSubmit, onCancel, isGenerating }: Props) {
  const [value, setValue] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (value.trim() && !isGenerating) {
      onSubmit(value.trim())
      setValue('')
    }
  }

  return (
    <form onSubmit={handleSubmit} className="p-4 border-t border-gray-700">
      <div className="flex gap-2 max-w-3xl mx-auto">
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSubmit(e) }
          }}
          placeholder="Describe the animation you want..."
          className="flex-1 bg-gray-800 border border-gray-600 rounded-lg p-3 text-sm resize-none focus:outline-none focus:border-blue-500 transition-colors"
          rows={2}
          disabled={isGenerating}
        />
        {isGenerating ? (
          <button
            type="button"
            onClick={onCancel}
            className="px-4 bg-red-600 hover:bg-red-700 rounded-lg transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="submit"
            disabled={!value.trim()}
            className="px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded-lg transition-colors"
          >
            <Send className="h-5 w-5" />
          </button>
        )}
      </div>
    </form>
  )
}
