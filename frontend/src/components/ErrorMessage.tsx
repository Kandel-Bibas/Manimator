interface Props {
  error: string
}

export default function ErrorMessage({ error }: Props) {
  return (
    <div className="bg-red-900/30 border border-red-800 rounded-lg p-4">
      <p className="text-red-300 text-sm">{error}</p>
      <p className="text-gray-400 text-xs mt-2">Try rephrasing your description or simplifying the animation.</p>
    </div>
  )
}
