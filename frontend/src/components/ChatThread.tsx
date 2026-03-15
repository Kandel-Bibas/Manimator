import type { Message, SSEEvent } from '../types'
import VideoPlayer from './VideoPlayer'
import ProgressBar from './ProgressBar'
import ErrorMessage from './ErrorMessage'

interface Props {
  messages: Message[]
  activeStatus: SSEEvent | null
  isGenerating: boolean
}

export default function ChatThread({ messages, activeStatus, isGenerating }: Props) {
  return (
    <div className="flex-1 overflow-y-auto p-6 space-y-4">
      {messages.map((msg) => (
        <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
          <div className={`max-w-2xl rounded-lg p-4 ${
            msg.role === 'user' ? 'bg-blue-600' : 'bg-gray-800 border border-gray-700'
          }`}>
            <p className="text-sm">{msg.content}</p>
            {msg.role === 'assistant' && msg.job_id && (
              <div className="mt-3">
                {msg.content === 'Animation generated successfully.' ? (
                  <VideoPlayer videoUrl={`/api/videos/${msg.job_id}/file`} />
                ) : (
                  <ErrorMessage error={msg.content} />
                )}
              </div>
            )}
          </div>
        </div>
      ))}
      {isGenerating && (
        <div className="flex justify-start">
          <div className="max-w-2xl w-full">
            <ProgressBar status={activeStatus} />
          </div>
        </div>
      )}
    </div>
  )
}
