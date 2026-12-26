export type NodeStatus =
  | 'pending'
  | 'active'
  | 'completed'
  | 'skipped'

export type SessionStatus =
  | 'active'
  | 'expired'
  | 'completed'

export type AssessmentType =
  | 'git'
  | 'mcq'
  | 'teach_back'

export type ProofStatus =
  | 'passed'
  | 'partial'
  | 'not_yet'

export interface SuccessCriterion {
  criterion_id: string
  description: string
  required: boolean
}

export interface LearningContract {
  contract_id: string
  contract_version: number
  goal_version: number
  topic: string
  agreed_goal: string
  time_budget_minutes: number
  assessment_reserve_minutes: number
  required_node_ids: string[]
  challenge_id: string
  success_criteria: SuccessCriterion[]
}

export interface KnowledgeNode {
  node_id: string
  title: string
  description: string
  estimated_minutes: number
  prerequisite_ids: string[]
  importance: number
  mastery_estimate: number
  required: boolean
  status: NodeStatus
  evidence_ids: string[]
}

export interface KnowledgeGraph {
  contract_id: string
  goal_version: number
  graph_version: number
  nodes: KnowledgeNode[]
}

export interface MCQOption {
  option_id: string
  text: string
}

export interface MCQContent {
  question: string
  options: MCQOption[]
}

export interface Challenge {
  challenge_id: string
  type: AssessmentType
  title: string
  instructions: string
  success_criteria: SuccessCriterion[]
  mcq: MCQContent | null
}

export interface LearningSession {
  session_id: string
  contract: LearningContract
  graph: KnowledgeGraph
  challenge: Challenge
  source: DataSource
  status: SessionStatus
  started_at: string
  deadline_at: string
  remaining_seconds: number
  current_node_id: string | null
  evidence_ids: string[]
}

export interface Evidence {
  evidence_id: string
  session_id: string
  challenge_id: string
  goal_version: number
  criterion_id: string
  passed: boolean
  feedback: string
  assisted: boolean
  created_at: string
}

export interface ProofOfLearning {
  record_id: string
  session_id: string
  goal_version: number
  challenge_id: string
  agreed_goal: string
  status: ProofStatus
  evidence: Evidence[]
  created_at: string
}

export interface APIError {
  error: {
    code: string
    message: string
  }
}

export type DataSource = 'ai' | 'fixture'

export type KnowledgeLevel =
  | 'beginner'
  | 'intermediate'
  | 'advanced'
  | 'unknown'

export interface DiscoverRequest {
  topic: string
  time_budget_minutes?: number | null
  knowledge_level?: KnowledgeLevel
}

export interface DiscoveryOption {
  option_id: string
  title: string
  description: string
  suggested_minutes: number
  learning_outcome: string
}

export interface BlindSpot {
  topic: string
  reason: string
}

export interface DiscoverResponse {
  needs_clarification: boolean
  message: string
  options: DiscoveryOption[]
  blind_spots: BlindSpot[]
  source: DataSource
}

export interface DiagnoseRequest {
  topic: string
  learning_outcome: string
  knowledge_level: string
  answers?: Record<string, string>
}

export interface DiagnosticQuestion {
  question_id: string
  question: string
}

export interface DiagnoseResponse {
  questions: DiagnosticQuestion[]
  mastery_estimates: Record<string, number>
  blind_spots: BlindSpot[]
  source: DataSource
}

export interface ContractRequest {
  topic: string
  learning_outcome: string
  time_budget_minutes: number
  mastery_estimates?: Record<string, number>
}

export interface ContractResponse {
  contract: LearningContract
  graph: KnowledgeGraph
  challenge: Challenge
  source: DataSource
}

export interface CreateSessionRequest {
  contract_id: string
  goal_version: number
}

export interface ReplanRequest {
  goal_version: number
  graph_version: number

  trigger:
    | 'time_shortage'
    | 'difficulty'
    | 'mastery_update'
    | 'manual'

  node_id?: string | null
  mastery_estimate?: number | null
  remaining_minutes?: number | null
}

export interface ReplanResponse {
  session: LearningSession

  outcome:
    | 'replanned'
    | 'unchanged'
    | 'needs_negotiation'

  reason: string
  skipped_node_ids: string[]
  suggested_extra_minutes: number
}

export interface ExtendRequest {
  goal_version: number
  extra_minutes: number
}

export interface CompleteNodeRequest {
  goal_version: number
  graph_version: number
  mastery_estimate?: number | null
}

export type GitAction =
  | 'status'
  | 'create_branch'
  | 'switch_branch'
  | 'stage'
  | 'unstage'
  | 'commit'
  | 'push'
  | 'create_pr'
  | 'reset'

export interface GitActionRequest {
  goal_version: number
  challenge_id: string
  action: GitAction
  arguments?: Record<string, unknown>
}

export interface GitActionResponse {
  session_id: string
  challenge_id: string
  goal_version: number
  accepted: boolean
  message: string
  state: Record<string, unknown>
}

export interface AssessmentRequest {
  session_id: string
  challenge_id: string
  goal_version: number
  answer?: string | null
  selected_option_id?: string | null
}

export interface LessonContent {
  node_id: string
  title: string
  explanation: string
  examples: string[]
  key_takeaways: string[]
}