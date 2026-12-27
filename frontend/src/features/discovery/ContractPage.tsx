import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiRequestError } from '../../shared/api/client'
import type { LearningSession } from '../../shared/api/types'
import { rememberSessionId } from '../../shared/api/learningHistory'
import { Button } from '../../shared/ui/Button'
import { Card } from '../../shared/ui/Card'
import { CriteriaList } from '../../shared/ui/CriteriaList'
import { useDiscoveryFlow } from './discoveryFlowState'
import { AIProgress } from '../../shared/ui/AIProgress'

export function ContractPage() {
  const { contractResponse } = useDiscoveryFlow()
  const navigate = useNavigate()
  const submitting = useRef(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  if (!contractResponse) {
    return (
      <main className="mx-auto w-full max-w-[1200px] px-5 py-10 sm:px-8">
        <Card className="grid gap-4">
          <h1 className="font-display text-3xl font-bold">
            Learning Contract
          </h1>
          <p>No learning contract yet. Choose a goal on Home first.</p>
          <Link className="font-semibold underline" to="/">
            Return to Home
          </Link>
        </Card>
      </main>
    )
  }

  const { contract, graph, challenge, source } = contractResponse
  const supported = challenge.type === 'mcq' || challenge.type === 'git'

  async function confirmContract() {
    if (!contractResponse || submitting.current || !supported) return

    submitting.current = true
    setLoading(true)
    setError('')

    try {
      const session = await api.post<LearningSession>('/session', {
        contract_id: contractResponse.contract.contract_id,
        goal_version: contractResponse.contract.goal_version,
      })

      if (!session.session_id) {
        throw new Error('Missing session ID')
      }

      rememberSessionId(session.session_id)
      navigate(`/learn?session_id=${encodeURIComponent(session.session_id)}`)
    } catch (failure) {
      setError(
        failure instanceof ApiRequestError
          ? failure.message
          : 'Unable to start the session. Please try again.',
      )
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }

  return (
    <main className="mx-auto grid w-full max-w-[1200px] gap-6 px-5 py-8 sm:px-8">
      <header className="grid gap-2">
        <h1 className="font-display text-3xl font-bold">
          Learning Contract
        </h1>
        <p className="text-on-surface-variant">
          Confirm your scope before the session timer begins.
        </p>
        <p className="font-mono text-sm">
          {source === 'ai' ? 'AI-generated' : 'Fixture demo'}
          {' · '}Contract v{contract.contract_version}
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="grid content-start gap-6 lg:col-span-7">
          <div className="grid gap-2">
            <p className="text-sm font-semibold">Agreed outcome</p>
            <h2 className="font-display text-2xl font-semibold">
              {contract.agreed_goal}
            </h2>
          </div>

          <div className="rounded-tile bg-surface-container-low p-5">
            <p className="text-sm font-semibold">Topic</p>
            <p className="mt-2">{contract.topic}</p>
          </div>

          <CriteriaList criteria={contract.success_criteria} />

          <p className="text-sm text-on-surface-variant">
            You can use hints. Your final result will record whether
            you completed the task independently or with assistance.
          </p>
        </Card>

        <div className="grid content-start gap-6 lg:col-span-5">
          <Card className="grid gap-4 bg-secondary-container">
            <h2 className="font-display text-xl font-semibold">
              Session scope
            </h2>
            <p>{contract.time_budget_minutes} minutes total</p>
            <p>
              {contract.assessment_reserve_minutes} minutes reserved
              for assessment
            </p>
            <p>
              Assessment: {challenge.type === 'mcq'
                ? 'Multiple choice'
                : challenge.type === 'git'
                  ? 'Git sandbox'
                  : 'Unsupported in the current flow'}
            </p>
          </Card>

          <Card variant="muted" className="grid gap-4">
            <h2 className="font-display text-xl font-semibold">
              Learning path
            </h2>
            <ul className="grid gap-3">
              {graph.nodes.map(node => (
                <li key={node.node_id}>
                  <p className="font-semibold">{node.title}</p>
                  <p className="text-sm text-on-surface-variant">
                    {node.estimated_minutes} min
                    {' · '}{node.required ? 'Required' : 'Optional'}
                  </p>
                </li>
              ))}
            </ul>
          </Card>

          {!supported && (
            <p role="alert" className="text-error">
              This assessment type is not supported yet.
              Return Home to generate a supported contract.
            </p>
          )}

          {error && <p role="alert" className="text-error">{error}</p>}

          {loading && (
            <AIProgress message="Starting your learning session…" />
          )}

          <div className="flex flex-wrap items-center gap-4">
            {!loading && (
              <Link className="font-semibold underline" to="/">
                Adjust goal
              </Link>
            )}
            <Button
              onClick={confirmContract}
              disabled={loading || !supported}
            >
              {loading
                ? 'Starting...'
                : error
                  ? 'Retry starting session'
                  : 'Lock learning contract'}
            </Button>
          </div>
        </div>
      </div>
    </main>
  )
}
