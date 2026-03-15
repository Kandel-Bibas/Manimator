import type { SSEEvent } from '../types'

const STEPS = ['generating', 'validating', 'rendering']

interface Props {
  status: SSEEvent | null
}

export default function ProgressBar({ status }: Props) {
  if (!status) return null

  const displayStatus = status.status === 'retrying' ? 'generating' : status.status
  const attempt = status.attempt

  return (
    <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
      {attempt && attempt > 1 && (
        <div className="mb-2">
          <span className="text-xs text-yellow-400">(Attempt {attempt}/3)</span>
          {status.reason && (
            <span className="text-xs text-gray-500 ml-2">— {status.reason}</span>
          )}
        </div>
      )}
      <div className="flex gap-2">
        {STEPS.map((step) => {
          const isActive = step === displayStatus
          const isPast = STEPS.indexOf(step) < STEPS.indexOf(displayStatus)
          return (
            <div key={step} className="flex-1">
              <div
                className={`h-2 rounded-full transition-colors ${
                  isActive ? 'bg-blue-500 animate-pulse' : isPast ? 'bg-blue-500' : 'bg-gray-600'
                }`}
              />
              <span className={`text-xs mt-1 block capitalize ${isActive ? 'text-blue-400' : 'text-gray-500'}`}>
                {step}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
