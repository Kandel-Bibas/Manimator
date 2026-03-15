import { useState, useEffect, useCallback } from 'react'
import api from '../api/client'
import type { SessionSummary, SessionDetail } from '../types'

export function useSessions() {
  const [sessions, setSessions] = useState<SessionSummary[]>([])

  const fetchSessions = useCallback(async () => {
    const resp = await api.get('/sessions')
    setSessions(resp.data)
  }, [])

  useEffect(() => { fetchSessions() }, [fetchSessions])

  const createSession = async (title?: string) => {
    const resp = await api.post('/sessions', { title })
    await fetchSessions()
    return resp.data.id as string
  }

  const deleteSession = async (id: string) => {
    await api.delete(`/sessions/${id}`)
    await fetchSessions()
  }

  return { sessions, createSession, deleteSession, refreshSessions: fetchSessions }
}

export function useSessionDetail(sessionId: string | null) {
  const [session, setSession] = useState<SessionDetail | null>(null)

  const fetchSession = useCallback(async () => {
    if (!sessionId) { setSession(null); return }
    const resp = await api.get(`/sessions/${sessionId}`)
    setSession(resp.data)
  }, [sessionId])

  useEffect(() => { fetchSession() }, [fetchSession])

  return { session, refreshSession: fetchSession }
}
