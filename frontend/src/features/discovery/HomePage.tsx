import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDiscoveryFlow } from './discoveryFlowState'
import { api, ApiRequestError } from '../../shared/api/client'
import type {
  DiscoverRequest,
  DiscoverResponse,
  KnowledgeLevel,
  ContractResponse,
  DiscoveryOption,
} from '../../shared/api/types'
import { Badge } from '../../shared/ui/Badge'
import { Button } from '../../shared/ui/Button'
import { Card } from '../../shared/ui/Card'
import { Input } from '../../shared/ui/Input'
import { AIProgress } from '../../shared/ui/AIProgress'

const knowledgeLevels: { value: KnowledgeLevel; label: string }[] = [
  { value: 'beginner', label: 'New to this' },
  { value: 'intermediate', label: 'Know the basics' },
  { value: 'advanced', label: 'Already familiar' },
  { value: 'unknown', label: 'Not sure yet' },
]

const durations = [15, 30, 45, 60]

export function HomePage() {
  const navigate = useNavigate()

  const {
    topic,
    setTopic,
    knowledgeLevel,
    setKnowledgeLevel,
    durationMinutes: duration,
    setDurationMinutes: setDuration,
    setSelectedOption,
    setDiagnosis,
    setContractResponse,
    discoveryResult: result,
    setDiscoveryResult: setResult,
  } = useDiscoveryFlow()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const submitting = useRef(false)

  function clearGeneratedFlow() {
    setResult(null)
    setSelectedOption(null)
    setDiagnosis(null)
    setContractResponse(null)
    setError('')
  }

  async function discover(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current) return

    const normalizedTopic = topic.trim()
    if (!normalizedTopic) {
      setError('Add a topic to discover learning options.')
      return
    }

    submitting.current = true
    setLoading(true)
    setError('')
    setSelectedOption(null)
    setDiagnosis(null)
    setContractResponse(null)

    const request: DiscoverRequest = {
      topic: normalizedTopic,
      knowledge_level: knowledgeLevel,
      time_budget_minutes: duration,
    }

    try {
      const response = await api.post<DiscoverResponse>('/discover', request)
      setResult(response)
    } catch {
      setError('We couldn’t load learning options right now. Your choices are saved—try again.')
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }

  async function chooseGoal(option: DiscoveryOption) {
    if (submitting.current) return

    submitting.current = true
    setLoading(true)
    setError('')
    setSelectedOption(option)
    setDiagnosis(null)
    setContractResponse(null)

    try {
      const response = await api.post<ContractResponse>('/contract', {
        topic: topic.trim(),
        learning_outcome: option.learning_outcome,
        time_budget_minutes: duration,
        mastery_estimates: {},
      })

      if (response.challenge.type !== 'mcq' && response.challenge.type !== 'git') {
        setError('This assessment is not supported yet. Please try again.')
        return
      }

      setContractResponse(response)
      navigate('/contract')
    } catch (failure) {
      setError(
        failure instanceof ApiRequestError
          ? failure.message
          : 'Unable to generate your contract. Please try again.',
      )
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }

  return (
    <main className="mx-auto grid w-full max-w-4xl gap-8 px-5 py-10 sm:px-8 sm:py-14">
      <header className="grid gap-3">
        <Badge tone="primary" className="uppercase tracking-wide">One focused session</Badge>
        <h1 className="font-display text-3xl font-bold tracking-tight text-on-surface sm:text-4xl">
          What would you like to learn?
        </h1>
        <p className="max-w-2xl text-lg text-on-surface-variant">
          Pick a topic, tell us what you know, and we’ll find a useful next step for the time you have.
        </p>
      </header>

      <Card as="section" aria-labelledby="discovery-form-title" className="grid gap-6">
        <h2 id="discovery-form-title" className="font-display text-xl font-semibold">Shape your session</h2>
        <form onSubmit={discover} className="grid gap-5">
          <Input
            label="Topic"
            name="topic"
            placeholder="For example, reading a balance sheet"
            value={topic}
            onChange={(event) => {
              setTopic(event.target.value)
              clearGeneratedFlow()
            }}
            required
            maxLength={1000}
            disabled={loading}
          />

          <div className="grid gap-5 sm:grid-cols-2">
            <div className="grid gap-1.5">
              <label htmlFor="knowledge-level" className="text-sm font-semibold text-on-surface">Knowledge level</label>
              <select
                id="knowledge-level"
                name="knowledge_level"
                value={knowledgeLevel}
                onChange={(event) => {
                  setKnowledgeLevel(event.target.value as KnowledgeLevel)
                  clearGeneratedFlow()
                }}
                disabled={loading}
                className="min-h-11 w-full cursor-pointer rounded-lg border border-outline-variant bg-surface-container-lowest px-3.5 text-base text-on-surface focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-60"
              >
                {knowledgeLevels.map((level) => (
                  <option key={level.value} value={level.value}>{level.label}</option>
                ))}
              </select>
            </div>

            <div className="grid gap-1.5">
              <label htmlFor="session-duration" className="text-sm font-semibold text-on-surface">Available time</label>
              <select
                id="session-duration"
                name="time_budget_minutes"
                value={duration}
                onChange={(event) => {
                  setDuration(Number(event.target.value))
                  clearGeneratedFlow()
                }}
                disabled={loading}
                className="min-h-11 w-full cursor-pointer rounded-lg border border-outline-variant bg-surface-container-lowest px-3.5 text-base text-on-surface focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-60"
              >
                {durations.map((minutes) => (
                  <option key={minutes} value={minutes}>{minutes} minutes</option>
                ))}
              </select>
            </div>
          </div>

          <Button type="submit" size="lg" disabled={loading}>
            {loading ? 'Discovering…' : error && !result ? 'Try again' : 'Discover'}
          </Button>
        </form>
      </Card>

      {loading && (
        <AIProgress message="AI is preparing your learning content. This may take a moment." />
      )}

      {error && (
        <Card as="section" variant="muted" aria-labelledby="discovery-error-title" className="grid gap-3">
          <h2 id="discovery-error-title" className="font-semibold text-error">We couldn’t complete discovery</h2>
          <p role="alert" className="text-on-surface-variant">{error}</p>
        </Card>
      )}

      {result && (
        <section aria-labelledby="options-title" className="grid gap-4">
          <div className="grid gap-2 sm:grid-cols-[1fr_auto] sm:items-end">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-on-surface-variant">Your next steps</p>
              <h2 id="options-title" className="font-display text-2xl font-bold text-on-surface">Choose a learning option</h2>
            </div>
            <Badge tone={result.source === 'ai' ? 'info' : 'neutral'}>
              {result.source === 'ai' ? 'Personalized suggestions' : 'Suggested options'}
            </Badge>
          </div>
          <p className="text-on-surface-variant">{result.message}</p>
          {result.needs_clarification && (
            <p className="rounded-lg bg-surface-container-low p-4 text-on-surface-variant">Review the options below and refine your topic if you need a closer fit.</p>
          )}
          <div className="grid gap-4">
            {result.options.map((option) => (
              <Card as="article" key={option.option_id} variant="outlined" className="grid gap-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h3 className="font-display text-lg font-semibold">{option.title}</h3>
                  <Badge tone="primary">{option.suggested_minutes} min</Badge>
                </div>
                <p className="text-on-surface-variant">{option.description}</p>
                <p><span className="font-semibold">You’ll learn:</span> {option.learning_outcome}</p>

                <Button
                  onClick={() => chooseGoal(option)}
                  disabled={loading}
                >
                  {loading ? 'Working...' : 'Choose this goal'}
                </Button>
              </Card>
            ))}
          </div>
          {result.blind_spots.length > 0 && (
            <Card as="section" variant="muted" aria-labelledby="blind-spots-title" className="grid gap-3">
              <h3 id="blind-spots-title" className="font-semibold">Things to keep in mind</h3>
              <ul className="grid gap-2">
                {result.blind_spots.map((blindSpot, index) => (
                  <li key={`${blindSpot.topic}-${index}`} className="text-on-surface-variant">
                    <span className="font-semibold text-on-surface">{blindSpot.topic}:</span> {blindSpot.reason}
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </section>
      )}
    </main>
  )
}
