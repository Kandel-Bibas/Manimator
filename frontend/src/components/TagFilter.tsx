interface Props {
  tags: string[]
  activeTags: string[]
  onToggle: (tag: string) => void
}

export default function TagFilter({ tags, activeTags, onToggle }: Props) {
  if (tags.length === 0) return null

  return (
    <div className="flex gap-2 flex-wrap">
      {tags.map((tag) => (
        <button
          key={tag}
          onClick={() => onToggle(tag)}
          className={`text-sm px-3 py-1 rounded-full border transition-colors ${
            activeTags.includes(tag)
              ? 'bg-blue-600 border-blue-600'
              : 'border-gray-600 hover:border-gray-400'
          }`}
        >
          {tag}
        </button>
      ))}
    </div>
  )
}
