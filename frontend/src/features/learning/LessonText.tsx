interface LessonTextProps {
  text: string
}

export function LessonText({ text }: LessonTextProps) {
  const parts = text.split(/(`[^`\r\n]+`|\*\*[^*\r\n]+\*\*)/g)

  return (
    <>
      {parts.map((part, index) => {
        if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
          return (
            <code
              key={index}
              className="rounded-md bg-surface-container px-1.5 py-0.5 font-mono text-[0.9em] text-on-surface"
            >
              {part.slice(1, -1)}
            </code>
          )
        }

        if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
          return (
            <strong key={index} className="font-semibold text-on-surface">
              {part.slice(2, -2)}
            </strong>
          )
        }

        return part
      })}
    </>
  )
}