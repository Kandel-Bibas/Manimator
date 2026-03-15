import { Download } from 'lucide-react'

interface Props {
  videoUrl: string
}

export default function VideoPlayer({ videoUrl }: Props) {
  return (
    <div className="bg-gray-800 rounded-lg overflow-hidden border border-gray-700">
      <div className="p-3 flex justify-between items-center border-b border-gray-700">
        <span className="text-sm font-medium">Generated Animation</span>
        <a
          href={videoUrl}
          download
          className="p-1.5 bg-blue-600 hover:bg-blue-700 rounded-full transition-colors"
          title="Download"
        >
          <Download className="h-4 w-4" />
        </a>
      </div>
      <div className="p-3">
        <video controls className="w-full rounded" preload="metadata">
          <source src={videoUrl} type="video/mp4" />
        </video>
      </div>
    </div>
  )
}
