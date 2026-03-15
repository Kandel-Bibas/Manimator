import { useState, useRef, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import Sidebar from '../components/Sidebar'
import ChatThread from '../components/ChatThread'
import PromptInput from '../components/PromptInput'
import { useSessions, useSessionDetail } from '../hooks/useSession'
import { useGenerate } from '../hooks/useGenerate'

export default function Chat() {
  const [searchParams] = useSearchParams()
  const [activeSessionId, setActiveSessionId] = useState<string | null>(
    searchParams.get('session')
  )

  useEffect(() => {
    const sessionFromUrl = searchParams.get('session')
    if (sessionFromUrl) setActiveSessionId(sessionFromUrl)
  }, [searchParams])

  const { sessions, createSession, deleteSession } = useSessions()
  const { session, refreshSession } = useSessionDetail(activeSessionId)
  const { generate, cancel, status, isGenerating } = useGenerate()
  const activeJobIdRef = useRef<string | null>(null)

  const handleNewSession = async () => {
    const id = await createSession()
    setActiveSessionId(id)
  }

  const handleSend = async (message: string) => {
    let sessionId = activeSessionId
    if (!sessionId) {
      sessionId = await createSession()
      setActiveSessionId(sessionId)
    }
    const jobId = await generate(sessionId, message, () => {
      refreshSession()
    })
    activeJobIdRef.current = jobId
  }

  const handleCancel = () => {
    if (activeJobIdRef.current) {
      cancel(activeJobIdRef.current)
    }
  }

  const handleDeleteSession = async (id: string) => {
    await deleteSession(id)
    if (activeSessionId === id) {
      setActiveSessionId(null)
    }
  }

  return (
    <div className="flex h-screen bg-gray-900 text-gray-100">
      <Sidebar
        sessions={sessions}
        activeId={activeSessionId}
        onSelect={setActiveSessionId}
        onCreate={handleNewSession}
        onDelete={handleDeleteSession}
      />
      <div className="flex-1 flex flex-col">
        {activeSessionId ? (
          <>
            <ChatThread
              messages={session?.messages || []}
              activeStatus={status}
              isGenerating={isGenerating}
            />
            <PromptInput
              onSubmit={handleSend}
              onCancel={handleCancel}
              isGenerating={isGenerating}
            />
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center">
            <h1 className="text-4xl font-bold font-mono mb-2">Manimator</h1>
            <p className="text-lg text-gray-400 italic mb-8">Manimating your vision, frame by frame</p>
            <button
              onClick={handleNewSession}
              className="px-6 py-3 bg-blue-600 hover:bg-blue-700 rounded-lg text-sm transition-colors"
            >
              Start a new session
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
