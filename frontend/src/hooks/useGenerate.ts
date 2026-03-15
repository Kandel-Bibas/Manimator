import { useState, useCallback, useRef } from 'react'
import api from '../api/client'
import type { SSEEvent } from '../types'

export function useGenerate() {
  const [status, setStatus] = useState<SSEEvent | null>(null)
  const [isGenerating, setIsGenerating] = useState(false)
  const eventSourceRef = useRef<EventSource | null>(null)

  const generate = useCallback(async (
    sessionId: string,
    message: string,
    onComplete: () => void,
  ) => {
    setIsGenerating(true)
    setStatus(null)

    const resp = await api.post(`/sessions/${sessionId}/generate`, { message })
    const jobId = resp.data.job_id

    const es = new EventSource(`/api/events/${jobId}`)
    eventSourceRef.current = es

    es.onmessage = (event) => {
      const data: SSEEvent = JSON.parse(event.data)
      setStatus(data)
      if (['completed', 'failed', 'cancelled'].includes(data.status)) {
        es.close()
        setIsGenerating(false)
        onComplete()
      }
    }

    es.onerror = () => {
      es.close()
      setIsGenerating(false)
      setStatus({ status: 'failed', error: 'Connection lost' })
      onComplete()
    }

    return jobId
  }, [])

  const cancel = useCallback(async (jobId: string) => {
    eventSourceRef.current?.close()
    await api.post(`/jobs/${jobId}/cancel`)
    setIsGenerating(false)
    setStatus({ status: 'cancelled' })
  }, [])

  return { generate, cancel, status, isGenerating }
}
