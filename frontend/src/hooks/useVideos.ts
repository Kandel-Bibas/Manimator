import { useState, useEffect, useCallback } from 'react'
import api from '../api/client'
import type { JobOut } from '../types'

export function useVideos() {
  const [videos, setVideos] = useState<JobOut[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [activeTags, setActiveTags] = useState<string[]>([])

  const fetchVideos = useCallback(async () => {
    const params = new URLSearchParams()
    params.set('page', String(page))
    params.set('limit', '12')
    activeTags.forEach((t) => params.append('tag', t))
    const resp = await api.get(`/videos?${params}`)
    setVideos(resp.data.videos)
    setTotal(resp.data.total)
  }, [page, activeTags])

  useEffect(() => { fetchVideos() }, [fetchVideos])

  return { videos, total, page, setPage, activeTags, setActiveTags, refreshVideos: fetchVideos }
}
