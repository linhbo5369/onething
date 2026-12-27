import './AIProgress.css'

type AIProgressProps = {
  message: string
}

export function AIProgress({ message }: AIProgressProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-atomic="true"
      className="grid gap-3"
    >
      <div
        aria-hidden="true"
        className="relative h-1.5 overflow-hidden rounded-pill bg-secondary-container"
      >
        <span className="ai-progress-segment absolute inset-y-0 left-0 rounded-pill bg-secondary" />
      </div>

      <p className="text-sm leading-relaxed text-on-surface-variant">
        {message}
      </p>
    </div>
  )
}