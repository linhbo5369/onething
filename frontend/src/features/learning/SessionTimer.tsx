import { useEffect, useState } from 'react'
import type { LearningSession } from '../../shared/api/types'
import { getRemainingTimeSeconds } from './learningSelectors'

interface SessionTimerProps {
  session: LearningSession
  isMutating: boolean
  onExtend: (options: { extra_minutes: number }) => Promise<unknown>
}

function formatTime(seconds: number): string {
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = seconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(remainingSeconds).padStart(2, '0')}`
}

export function SessionTimer({ session, isMutating, onExtend }: SessionTimerProps) {
  const [now, setNow] = useState(() => Date.now())

  const completed = session.status === 'completed'
  const deadline = session.deadline_at

  const remainingSeconds = completed
    ? session.remaining_seconds
    : getRemainingTimeSeconds(session, now)

  const expired =
    !completed &&
    (session.status === 'expired' || remainingSeconds === 0)

  useEffect(() => {
    if (completed) return

    const interval = window.setInterval(() => {
      const currentTime = Date.now()

      setNow(currentTime)

      if (Date.parse(deadline) <= currentTime) {
        window.clearInterval(interval)
      }
    }, 1000)

    return () => window.clearInterval(interval)
  }, [completed, deadline])

    return (
    <section
      className="flex h-full min-w-0 flex-col rounded-gadget bg-surface-container p-5 lg:p-6"
      aria-labelledby="session-timer-title"
    >
      <h2
        id="session-timer-title"
        className="text-xs font-semibold uppercase tracking-[0.14em] text-on-surface-variant"
      >
        Session timer
      </h2>

      <p
        className="mt-4 font-mono text-5xl font-medium leading-none tracking-tight tabular-nums text-on-surface"
        role="timer"
        aria-label={`${formatTime(remainingSeconds)} remaining`}
      >
        {formatTime(remainingSeconds)}
      </p>

      <p className="mt-3 text-sm font-medium text-on-surface">
        {completed ? 'Session completed' : expired ? 'Time is up' : 'Remaining'}
      </p>

      <p className="mt-1 text-xs leading-relaxed text-on-surface-variant">
        {session.contract.assessment_reserve_minutes} min reserved for assessment
      </p>

      <div className="mt-auto pt-5">
        <button
          className="w-full cursor-pointer rounded-full bg-surface-container-lowest px-4 py-3 text-sm font-semibold text-on-surface transition-colors duration-150 hover:bg-surface-container-high focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
          type="button"
          disabled={completed || isMutating}
          onClick={() => void onExtend({ extra_minutes: 15 })}
        >
          {isMutating ? 'Updating…' : 'Extend +15m'}
        </button>
      </div>
    </section>
  )
}
