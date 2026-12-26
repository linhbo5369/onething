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
    <section className="min-w-0 rounded-gadget bg-surface-container p-6" aria-labelledby="session-timer-title">
      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-on-surface-variant">Session timer</p>
      <h2 id="session-timer-title" className="sr-only">Session timer</h2>
      <p className="mt-3 font-mono text-4xl font-medium leading-none tracking-tight text-on-surface" role="timer" aria-label={`${formatTime(remainingSeconds)} remaining`}>
        {formatTime(remainingSeconds)}
      </p>
      <p className="mt-3 text-sm text-on-surface-variant">
        {completed ? 'Session completed' : expired ? 'Time is up' : 'Remaining'}
        <span className="mt-1 block">{session.contract.assessment_reserve_minutes} min reserved for assessment</span>
      </p>
      <button
        className="mt-5 w-full cursor-pointer rounded-full bg-primary px-4 py-2.5 text-sm font-semibold text-on-primary transition-colors duration-150 hover:bg-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
        type="button"
        disabled={completed || isMutating}
        onClick={() => void onExtend({ extra_minutes: 15 })}
      >
        {isMutating ? 'Updating…' : 'Extend +15m'}
      </button>
    </section>
  )
}
