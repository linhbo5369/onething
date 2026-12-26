import type {
  LearningSession,
  ProofOfLearning,
} from '../../shared/api/types'
import { GitSandbox } from '../evidence/GitSandbox'
import { McqChallenge } from '../evidence/McqChallenge'

interface LearningAssessmentProps {
  session: LearningSession
  expired: boolean
  onAssessed?: (proof: ProofOfLearning) => void
}

export function LearningAssessment({
  session,
  expired,
  onAssessed,
}: LearningAssessmentProps) {
  const { challenge, contract } = session

  const hasPracticeCard =
  session.status === 'active' &&
  !expired &&
  (
    challenge.type === 'git' ||
    (challenge.type === 'mcq' && Boolean(challenge.mcq))
  )

  const challengeProps = {
    sessionId: session.session_id,
    challengeId: challenge.challenge_id,
    goalVersion: contract.goal_version,
    onAssessed,
  }

  return (
    <section
      className={`min-w-0 lg:col-span-7 ${
        hasPracticeCard
          ? ''
          : 'rounded-gadget bg-surface-container-low p-5 sm:p-6'
      }`}
      aria-labelledby="practice-title"
    >
      {session.status === 'completed' ? (
        <>
          <h2
            id="practice-title"
            className="font-display text-2xl font-bold text-on-surface"
          >
            Assessment complete
          </h2>

          <p className="mt-3 text-on-surface-variant">
            Your learning session has been completed.
          </p>
        </>
      ) : expired ? (
        <>
          <h2
            id="practice-title"
            className="font-display text-2xl font-bold text-on-surface"
          >
            Practice paused
          </h2>

          <p className="mt-3 text-on-surface-variant">
            Extend your session to continue the assessment.
          </p>
        </>
      ) : (
        <>
          <h2
            id="practice-title"
            className="sr-only"
          >
            Practice and assessment
          </h2>

          {challenge.type === 'git' ? (
            <GitSandbox {...challengeProps} />
          ) : challenge.type === 'mcq' && challenge.mcq ? (
            <McqChallenge
              {...challengeProps}
              question={challenge.mcq.question}
              options={challenge.mcq.options}
              criteria={challenge.success_criteria}
            />
          ) : (
            <p
              className="text-on-surface-variant"
              role="alert"
            >
              This assessment is currently unavailable.
            </p>
          )}
        </>
      )}
    </section>
  )
}