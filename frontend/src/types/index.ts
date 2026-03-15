export interface SessionSummary {
  id: string
  title: string | null
  created_at: string
  updated_at: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  job_id: string | null
  created_at: string
}

export interface SessionDetail {
  id: string
  title: string | null
  messages: Message[]
  created_at: string
  updated_at: string
}

export interface JobOut {
  id: string
  prompt: string
  status: string
  video_url: string | null
  code: string | null
  error_message: string | null
  tags: string[]
  session_id: string
  created_at: string
  completed_at: string | null
}

export interface SSEEvent {
  status: string
  attempt?: number
  video_url?: string
  error?: string
  reason?: string
}
