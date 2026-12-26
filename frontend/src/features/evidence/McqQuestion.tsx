type McqQuestionProps = {
    question: string
}

export function McqQuestion({ question }: McqQuestionProps) {
    const parts = question.split(
        /```([a-zA-Z0-9_+#.-]*)[ \t]*\r?\n([\s\S]*?)```/g,
    )

    return (
        <span className="block min-w-0 space-y-3">
            {parts.map((part, index) => {
                if (index % 3 === 1) {
                    return null
                }

                if (index % 3 === 2) {
                    const language = parts[index - 1]

                    return (
                        <span
                            key={index}
                            className="block min-w-0 overflow-hidden rounded-tile bg-primary text-on-primary"
                        >
                            {language && (
                                <span className="block px-4 pt-3 font-mono text-xs font-normal opacity-70">
                                    {language}
                                </span>
                            )}

                            <code
                                className="block overflow-x-auto whitespace-pre p-4 font-mono text-sm font-normal leading-relaxed"
                            >
                                {part.replace(/\r?\n$/, '')}
                            </code>
                        </span>
                    )
                }

                if (!part.trim()) {
                    return null
                }

                return (
                    <span
                        key={index}
                        className="block whitespace-pre-wrap break-words"
                    >
                        {part.trim()}
                    </span>
                )
            })}
        </span>
    )
}