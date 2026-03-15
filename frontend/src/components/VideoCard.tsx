import { useNavigate } from 'react-router-dom'
import type { JobOut } from '../types'

interface Props {
  video: JobOut
}

export default function VideoCard({ video }: Props) {
  const navigate = useNavigate()

  return (
    <div
      onClick={() => navigate(`/?session=${video.session_id}`)}
      className="bg-gray-800 rounded-lg overflow-hidden border border-gray-700 cursor-pointer hover:border-gray-500 transition-colors"
    >
      <div className="aspect-video bg-gray-900">
        <video preload="metadata" className="w-full h-full object-cover">
          <source src={video.video_url || ''} type="video/mp4" />
        </video>
      </div>
      <div className="p-3">
        <p className="text-sm truncate">{video.prompt}</p>
        {video.tags.length > 0 && (
          <div className="flex gap-1 mt-2 flex-wrap">
            {video.tags.map((t) => (
              <span key={t} className="text-xs bg-gray-700 px-2 py-0.5 rounded-full">{t}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
