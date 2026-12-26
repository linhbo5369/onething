# OneThing — API Contract v1

## 1. Conventions

- Base URL: /api
- Content-Type: application/json
- Field naming: snake_case
- IDs: strings
- Time budgets and lesson durations: minutes
- Timestamps: ISO 8601 UTC
- Contract version starts at 1.
- Goal version starts at 1.
- Graph version starts at 1.

## 2. Module Ownership

- Vy: Discovery, Diagnose, Contract, initial Graph, shared UI.
- Linh: Session, Learning Workspace, GPS, Replan, Extend.
- Oanh: Playground, Challenge, Assessment, Evidence, Proof.

## 3. Shared Models

### LearningContract

- contract_id: string
- contract_version: integer
- goal_version: integer
- topic: string
- agreed_goal: string
- time_budget_minutes: integer
- assessment_reserve_minutes: integer
- required_node_ids: string[]
- challenge_id: string
- success_criteria: SuccessCriterion[]

### KnowledgeNode

- node_id: string
- title: string
- description: string
- estimated_minutes: integer
- prerequisite_ids: string[]
- importance: number (0-1)
- mastery_estimate: number (0-1)
- required: boolean
- status: pending | active | completed | skipped
- evidence_ids: string[]

### KnowledgeGraph

- contract_id: string
- goal_version: integer
- graph_version: integer
- nodes: KnowledgeNode[]

### LearningSession

- session_id: string
- contract: LearningContract
- graph: KnowledgeGraph
- challenge: Challenge
- status: active | expired | completed
- started_at: string
- deadline_at: string
- remaining_seconds: integer
- current_node_id: string | null
- evidence_ids: string[]

### SuccessCriterion

- criterion_id: string
- description: string
- required: boolean
- check_type: string
- expected: object

### Challenge

- challenge_id: string
- type: git | mcq | teach_back
- title: string
- instructions: string
- initial_state: object
- success_criteria: SuccessCriterion[]

### Evidence

- evidence_id: string
- session_id: string
- challenge_id: string
- goal_version: integer
- criterion_id: string
- passed: boolean
- feedback: string
- assisted: boolean
- created_at: string

### ProofOfLearning

- record_id: string
- session_id: string
- goal_version: integer
- challenge_id: string
- agreed_goal: string
- status: passed | partial | not_yet
- evidence: Evidence[]
- created_at: string

## 4. Endpoints

| Method | Path | Owner | Response |
|---|---|---|---|
| POST | /api/discover | Vy | Discovery options |
| POST | /api/diagnose | Vy | Diagnostic result |
| POST | /api/contract | Vy | Contract + Graph + Challenge |
| POST | /api/session | Linh | LearningSession |
| GET | /api/session/{id} | Linh | LearningSession |
| POST | /api/session/{id}/replan | Linh | Updated session + reason |
| POST | /api/session/{id}/extend | Linh | Updated session |
| POST | /api/session/{id}/git/action | Oanh | Updated Git state |
| POST | /api/assessment | Oanh | ProofOfLearning |
| GET | /api/record/{id} | Oanh | ProofOfLearning |

## 5. Integration Rules

- Graph must be a DAG with unique node IDs.
- Required nodes and their prerequisites cannot be silently removed.
- Replanning preserves assessment time.
- Replanning increments graph_version.
- Changing the agreed goal requires user confirmation and increments goal_version.
- Extending a session preserves completed nodes and evidence.
- Assessment uses server-owned session and challenge state.
- Assessment must reject stale goal_version values.
- Evidence from an old goal version cannot automatically pass a new goal.
- All required criteria must pass before awarding passed status.
- Git challenges are deterministic simulations, not shell execution.
- A commit-only challenge must not require push or PR creation.
- AI-generated feedback cannot override deterministic Git grading.
- Demo fixtures must be clearly distinguished from live AI responses.

## 6. Error Format

{
  "error": {
    "code": "STALE_GOAL_VERSION",
    "message": "The learning goal has changed."
  }
}

Suggested HTTP statuses:
- 400: invalid action or graph
- 404: session or record not found
- 409: stale version or conflicting state
- 422: validation failure
- 503: AI provider unavailable

## 7. Frontend Routes

- / : Discovery (Vy)
- /contract : Learning Contract (Vy)
- /learn : Learning Workspace (Linh)
- /record : Proof of Learning (Oanh)

## 8. Shared Files

- backend/app/schemas/
- frontend/src/shared/api/types.ts
- frontend/src/shared/api/client.ts
- fixtures/git_session.json
- fixtures/llm_session.json
- fixtures/ocean_discovery.json

Changes to shared schemas and endpoints require team agreement.

## 9. Endpoint Request and Response Models

| Endpoint | Request | Response |
|---|---|---|
| POST /api/discover | DiscoverRequest | DiscoverResponse |
| POST /api/diagnose | DiagnoseRequest | DiagnoseResponse |
| POST /api/contract | ContractRequest | ContractResponse |
| POST /api/session | CreateSessionRequest | LearningSession |
| GET /api/session/{id} | None | LearningSession |
| POST /api/session/{id}/replan | ReplanRequest | ReplanResponse |
| POST /api/session/{id}/extend | ExtendRequest | LearningSession |
| POST /api/session/{id}/nodes/{node_id}/complete | CompleteNodeRequest | LearningSession |
| POST /api/session/{id}/git/action | GitActionRequest | GitActionResponse |
| POST /api/assessment | AssessmentRequest | ProofOfLearning |
| GET /api/record/{id} | None | ProofOfLearning |

## 10. State Ownership

- Discovery owns contract and initial graph generation.
- Contracts and challenges must be stored on the server.
- Session creation resolves the stored contract by ID and version.
- Learning owns session state, deadlines and graph updates.
- Evidence owns Git simulation and assessment logic.
- Learning and Evidence share one server-side session store.
- Client-provided remaining time may shorten a plan but
  cannot increase the authoritative server deadline.
- Git assessment reads server-owned simulation state.
- Assisted status is derived from server-owned hint history.
- Assessment criteria cannot be replaced by client requests.
- Fixture data must be labelled as fixture data.
- Backend Pydantic models and frontend TypeScript interfaces
  are the canonical field definitions.

## 11. Shared State Integration

Linh owns backend/app/store.py.

The shared store contains:

- contracts: contract_id -> ContractResponse
- sessions: session_id -> LearningSession
- practice_states: session_id -> practice state
- records: record_id -> ProofOfLearning
- hint_history: session_id -> hint events

Vy stores generated contracts in the shared store.

Linh creates sessions from stored contracts and initializes
practice state from the challenge's initial_state.

Oanh reads and updates practice state through the shared store.

All modules must use the same store instance.

Mutable challenge state must be copied for each session.

The server is the authoritative source of session state.

For the MVP, storage is in memory and deployment uses
a single backend worker. Restarting the server resets state.

Goal renegotiation and hint tracking require additional
endpoint definitions before implementation.