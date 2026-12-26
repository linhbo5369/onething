# OneThing — API Contract v1.1

## 1. Conventions

- Base URL: /api
- Content-Type: application/json
- Field naming: snake_case
- IDs: strings
- Time budgets and lesson durations: minutes
- Remaining session time: seconds
- Timestamps: ISO 8601 UTC
- Contract version starts at 1.
- Goal version starts at 1.
- Graph version starts at 1.
- DataSource: ai | fixture

This document defines the agreed integration contract. An endpoint listed here is not necessarily implemented yet.

## 2. Module Ownership

### Vy — Discovery & Design

- Discovery
- Diagnose
- Contract generation
- Initial knowledge graph generation and validation
- Challenge and rubric generation
- Shared LLM client
- Shared UI components

### Linh — Learning & Core Architecture

- Shared schemas
- Shared store
- Session lifecycle
- Learning Workspace
- Learning GPS
- Replan
- Extend
- Dynamic lesson generation and caching

### Oanh — Practice & Evidence

- Playground
- Git simulation
- MCQ assessment
- Teach-back assessment
- Evidence
- Proof of Learning
- Deployment and DevOps

## 3. Shared Models

### 3.1. Internal and Public Models

Internal models contain authoritative server-owned data.

Public models define the data that may be returned to the frontend.

Internal assessment data must not be returned directly through HTTP responses.

Backend public DTOs are defined in:

backend/app/schemas/public.py

Frontend interfaces are defined in:

frontend/src/shared/api/types.ts

Frontend interfaces represent public API payloads, not internal grading models.

### 3.2. LearningContract — Internal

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

PublicLearningContract uses the same fields but contains PublicSuccessCriterion[].

### 3.3. KnowledgeNode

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

### 3.4. KnowledgeGraph

- contract_id: string
- goal_version: integer
- graph_version: integer
- nodes: KnowledgeNode[]

### 3.5. LearningSession — Internal

- session_id: string
- contract: LearningContract
- graph: KnowledgeGraph
- challenge: Challenge
- source: ai | fixture
- status: active | expired | completed
- started_at: string
- deadline_at: string
- remaining_seconds: integer
- current_node_id: string | null
- evidence_ids: string[]

PublicLearningSession replaces LearningContract and Challenge with their public equivalents.

The source field is required and inherited from the stored ContractResponse.

### 3.6. SuccessCriterion — Internal

- criterion_id: string
- description: string
- required: boolean
- check_type: string
- expected: object

### 3.7. PublicSuccessCriterion

- criterion_id: string
- description: string
- required: boolean

The check_type and expected fields are private grading data.

### 3.8. MCQOption

- option_id: string
- text: string

### 3.9. MCQContent — Internal

- question: string
- options: MCQOption[]
- correct_option_id: string

Validation rules:

- At least two options.
- At most six options.
- Option IDs must be unique.
- correct_option_id must reference an existing option.

### 3.10. PublicMCQContent

- question: string
- options: MCQOption[]

The correct_option_id field must never be included in the public challenge payload.

### 3.11. Challenge — Internal

- challenge_id: string
- type: git | mcq | teach_back
- title: string
- instructions: string
- initial_state: object
- success_criteria: SuccessCriterion[]
- mcq: MCQContent | null

Validation rules:

- MCQ challenges require MCQContent.
- Non-MCQ challenges must not contain MCQContent.
- Criterion IDs must be unique within a challenge.
- At least one required criterion must exist.

### 3.12. PublicChallenge

- challenge_id: string
- type: git | mcq | teach_back
- title: string
- instructions: string
- success_criteria: PublicSuccessCriterion[]
- mcq: PublicMCQContent | null

Raw initial_state is not included.

Git simulation state must be exposed separately through an explicitly controlled public state payload.

### 3.13. ContractResponse — Internal

- contract: LearningContract
- graph: KnowledgeGraph
- challenge: Challenge
- source: ai | fixture

PublicContractResponse uses PublicLearningContract and PublicChallenge.

### 3.14. LessonContent

- node_id: string
- title: string
- explanation: string
- examples: string[]
- key_takeaways: string[]

Validation rules:

- node_id, title and explanation must not be empty.
- examples may be empty.
- key_takeaways must contain at least one item.

LessonContent is independent of KnowledgeNode.

Lessons are intended to be generated on demand and cached on the backend.

The lesson endpoint and caching service are implemented and verified through automated tests and a live DeepSeek smoke test.

### 3.15. Evidence

- evidence_id: string
- session_id: string
- challenge_id: string
- goal_version: integer
- criterion_id: string
- passed: boolean
- feedback: string
- assisted: boolean
- created_at: string

### 3.16. ProofOfLearning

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
| POST | /api/contract | Vy | PublicContractResponse |
| POST | /api/session | Linh | PublicLearningSession |
| GET | /api/session/{id} | Linh | PublicLearningSession |
| POST | /api/session/{id}/replan | Linh | PublicReplanResponse |
| POST | /api/session/{id}/extend | Linh | PublicLearningSession |
| POST | /api/session/{id}/nodes/{node_id}/complete | Linh | PublicLearningSession |
| GET | /api/session/{id}/nodes/{node_id}/lesson | Linh | LessonContent |
| POST | /api/session/{id}/git/action | Oanh | Public Git state |
| POST | /api/assessment | Oanh | ProofOfLearning |
| GET | /api/record/{id} | Oanh | ProofOfLearning |

The lesson endpoint is implemented and verified with live DeepSeek generation, session validation, and cache preservation across GPS replanning.

## 5. Integration Rules

### 5.1. Graph and Learning

- Graph must be a DAG with unique node IDs.
- Initial AI-generated graphs should contain 4-8 nodes.
- All prerequisite references must exist.
- Required nodes and their prerequisites cannot be silently removed.
- Replanning preserves assessment time.
- Replanning increments graph_version when the graph changes.
- Changing the agreed goal requires user confirmation and increments goal_version.
- Extending a session preserves completed nodes and evidence.
- Completing learning nodes does not automatically award Proof of Learning.

#### Learning GPS Replan Behavior

- Replanning uses the server-authoritative remaining session time.
- Client-provided remaining_minutes may reduce the planning budget but cannot extend the session deadline.
- Required nodes, prerequisites and assessment reserve must be protected.
- Completed nodes, evidence, practice state and the agreed learning goal must be preserved.
- Extending the session and replanning are separate operations.
- Graph version increments exactly once when a meaningful graph change occurs, including mastery updates.
- Infeasible replanning must not persist tentative graph or mastery changes.

Valid planning outcomes (HTTP 200):

| Outcome | Meaning |
|---|---|
| replanned | The learning graph or mastery metadata changed. |
| unchanged | No meaningful graph change was required. |
| needs_negotiation | Insufficient time to satisfy required learning and assessment. |

Replan error codes:

| HTTP status | Error code |
|---|---|
| 404 | SESSION_NOT_FOUND |
| 404 | NODE_NOT_FOUND |
| 409 | SESSION_NOT_ACTIVE |
| 409 | STALE_GOAL_VERSION |
| 409 | STALE_GRAPH_VERSION |
| 422 | NODE_ID_REQUIRED |
| 422 | VALIDATION_ERROR |

When mastery_estimate is provided, node_id is required.

On STALE_GRAPH_VERSION, the frontend must refresh the authoritative session before retrying.

### 5.2. Assessment

- Assessment uses server-owned session and challenge state.
- Assessment must reject stale goal_version values.
- Evidence from an old goal version cannot automatically pass a new goal.
- All required criteria must pass before awarding passed status.
- MCQ assessment is deterministic.
- The frontend submits selected_option_id.
- The backend compares the submitted ID against stored correct_option_id.
- Teach-back assessment uses criterion-level evaluation.
- AI evaluation results must reference the expected criterion IDs without duplicates or missing criteria.
- An AI provider failure must not be recorded as a failed learner assessment.
- Git challenges are deterministic simulations, not shell execution.
- A commit-only challenge must not require push or PR creation.
- AI-generated feedback cannot override deterministic Git grading.

### 5.3. Public Data Exposure

The following fields must not appear in public contract, session or replan payloads:

- expected
- check_type
- correct_option_id
- initial_state

Internal models must be converted to public DTOs before returning HTTP responses.

AI-generated public text must also avoid revealing private answers or grading data.

### 5.4. Data Provenance

- Demo fixtures must be clearly distinguished from live AI responses.
- source = ai indicates AI-generated contract data.
- source = fixture indicates fixture-based contract data.
- Sessions inherit the source of their stored contract.
- AI failures must not trigger silent fixture fallback.

## 6. Error Format

```json
{
  "error": {
    "code": "STALE_GOAL_VERSION",
    "message": "The learning goal has changed."
  }
}
```

Suggested HTTP statuses:

- 400: invalid action or graph
- 404: session, node or record not found
- 409: stale version or conflicting state
- 422: validation failure
- 503: AI provider or AI generation failure

AI failures must use safe error messages.

API keys, raw provider errors and private grading data must not be exposed to clients.

The common HTTP error handlers still require implementation and endpoint-level verification.

## 7. Frontend Routes

- / : Discovery (Vy)
- /contract : Learning Contract (Vy)
- /learn : Learning Workspace (Linh)
- /record : Proof of Learning (Oanh)

## 8. Shared Files

- backend/app/schemas/
- backend/app/schemas/public.py
- backend/app/store.py
- backend/app/llm/client.py (planned)
- frontend/src/shared/api/types.ts
- frontend/src/shared/api/client.ts
- fixtures/git_session.json
- fixtures/llm_session.json
- fixtures/ocean_discovery.json

Changes to shared schemas and endpoints require team agreement.

## 9. Endpoint Request and Response Models

| Endpoint | Request | Backend Public Response |
|---|---|---|
| POST /api/discover | DiscoverRequest | DiscoverResponse |
| POST /api/diagnose | DiagnoseRequest | DiagnoseResponse |
| POST /api/contract | ContractRequest | PublicContractResponse |
| POST /api/session | CreateSessionRequest | PublicLearningSession |
| GET /api/session/{id} | None | PublicLearningSession |
| POST /api/session/{id}/replan | ReplanRequest | PublicReplanResponse |
| POST /api/session/{id}/extend | ExtendRequest | PublicLearningSession |
| POST /api/session/{id}/nodes/{node_id}/complete | CompleteNodeRequest | PublicLearningSession |
| GET /api/session/{id}/nodes/{node_id}/lesson | None | LessonContent |
| POST /api/session/{id}/git/action | GitActionRequest | GitActionResponse |
| POST /api/assessment | AssessmentRequest | ProofOfLearning |
| GET /api/record/{id} | None | ProofOfLearning |

Frontend TypeScript names remain:

- ContractResponse
- LearningSession
- ReplanResponse
- LearningContract
- Challenge
- SuccessCriterion
- MCQContent

These frontend types correspond to backend public DTOs.

## 10. State Ownership

- Discovery owns contract and initial graph generation.
- Contracts and challenges must be stored on the server.
- Session creation resolves the stored contract by ID and version.
- Learning owns session state, deadlines and graph updates.
- Evidence owns Git simulation and assessment logic.
- Learning and Evidence share one server-side session store.
- Client-provided remaining time may shorten a plan but cannot increase the authoritative server deadline.
- Git assessment reads server-owned simulation state.
- Assisted status is derived from server-owned hint history.
- Assessment criteria cannot be replaced by client requests.
- Fixture data must be labelled as fixture data.
- Backend Pydantic models and frontend TypeScript interfaces are the canonical field definitions.
- Lesson generation must not change the agreed goal or graph implicitly.

## 11. Shared State Integration

Linh owns backend/app/store.py.

The shared store contains:

- contracts: contract_id -> ContractResponse
- sessions: session_id -> LearningSession
- practice_states: session_id -> practice state
- records: record_id -> ProofOfLearning
- hint_history: session_id -> hint events

Vy stores generated internal contracts in the shared store.

Linh creates sessions from stored contracts and initializes practice state from the challenge's initial_state.

Oanh reads and updates practice state through the shared store.

All modules must use the same store instance.

Mutable challenge state must be copied for each session.

The server is the authoritative source of session state.

For the MVP, storage is in memory and deployment uses a single backend worker. Restarting the server resets state.

Goal renegotiation and hint tracking require additional endpoint definitions before implementation.

Lesson caching is a planned extension and is not yet part of the shared store.

## 12. Public DTO Integration

Public conversion functions:

- to_public_criterion
- to_public_challenge
- to_public_contract
- to_public_contract_response
- to_public_session
- to_public_replan_response

### Vy — Contract Endpoint

1. Generate and validate the internal ContractResponse.
2. Validate graph and cross-model consistency.
3. Store the internal ContractResponse.
4. Return to_public_contract_response(response).
5. Declare PublicContractResponse as the HTTP response model.

### Linh — Session Endpoints

1. Resolve stored internal contract.
2. Create or update internal LearningSession.
3. Save internal session.
4. Return to_public_session(session).

Replan responses must use to_public_replan_response.

### Oanh — Assessment

1. Resolve the authoritative internal session.
2. Validate challenge ID and goal version.
3. Read internal criteria and answers.
4. Evaluate learner submission.
5. Store evidence and Proof of Learning.
6. Return the public result.

Private answers must not be accepted as authoritative values from frontend requests.

## 13. Shared LLM Client

Owner: Vy.

Planned module:

backend/app/llm/client.py

Provider: DeepSeek.

SDK: openai, using the OpenAI-compatible DeepSeek API.

Preferred model: DeepSeek V4.1 Flash, subject to API availability and model ID verification.

Environment variables:

- LLM_API_KEY
- LLM_MODEL
- LLM_BASE_URL

Default intended base URL:

https://api.deepseek.com

API keys must remain server-side and must not be committed to Git.

### 13.1. Agreed Interface

```python
from app.llm.client import generate_structured, LLMError

result = await generate_structured(
    system_prompt="...",
    user_prompt="...",
    response_model=YourPydanticModel,
)
```

The function returns a validated instance of response_model.

### 13.2. Client Responsibilities

- Asynchronous provider requests.
- JSON output handling.
- Pydantic runtime validation.
- Request timeout.
- Bounded retry for retryable failures.
- Safe error messages.
- Token usage control.

### 13.3. Error Handling

LLMError exposes:

- code: string
- message: string

Timeout, provider failure, quota exhaustion or invalid generated output must raise LLMError after applicable bounded retries.

Routers map LLMError to HTTP 503 using the common error format.

Calling modules must not add overlapping retry loops.

### 13.4. Separation of Responsibilities

The shared LLM client must not:

- Modify the shared store.
- Save Evidence or Proof of Learning.
- Change session deadlines.
- Change learning goals.
- Automatically fall back to fixtures.
- Contain feature-specific business logic.

### 13.5. AI Usage

AI-powered operations:

- Discovery
- Diagnose
- Contract generation
- Initial graph generation
- Challenge and rubric generation
- Dynamic lesson generation
- Teach-back evaluation

Deterministic operations:

- Session lifecycle
- Learning GPS
- DAG validation
- Time calculations
- MCQ grading
- Git simulation and grading
- Proof status calculation

## 14. Verification and Current Limitations

Shared schema verification includes:

- Internal MCQ validation.
- Public DTO private-field exclusion.
- Session source preservation.
- Public graph mutation isolation.
- LessonContent validation.
- Frontend TypeScript compilation.
- Frontend production build.
- ESLint.
- Frontend regression tests.

The following still require implementation or verification:

- Actual HTTP endpoint integration.
- Live DeepSeek structured output requests.
- Safe HTTP validation error responses.
- Dynamic lesson generation and caching.
- Semantic answer leakage prevention.
- Complete end-to-end learning flow.
- Production authentication and authorization.

Passing schema tests does not prove complete API security.

## Dynamic Lesson API

### Endpoint

GET /api/session/{session_id}/nodes/{node_id}/lesson

Generates or retrieves a personalized lesson for an eligible learning node.

### Path Parameters

| Parameter | Type | Description |
|---|---|---|
| session_id | string | Learning session identifier |
| node_id | string | Knowledge graph node identifier |

### Success Response — HTTP 200

```json
{
  "node_id": "repo",
  "title": "Repository Basics",
  "explanation": "A Git repository tracks project history.",
  "examples": [
    "Use git status to inspect your working tree."
  ],
  "key_takeaways": [
    "The working tree contains your current files."
  ]
}
```

### Error Responses

| HTTP Status | Error Code |
|---|---|
| 404 | SESSION_NOT_FOUND |
| 404 | NODE_NOT_FOUND |
| 409 | SESSION_NOT_ACTIVE |
| 409 | NODE_SKIPPED |
| 409 | PREREQUISITES_NOT_MET |
| 409 | STALE_GOAL_VERSION |
| 409 | STALE_GRAPH_VERSION |
| 503 | LESSON_GENERATION_FAILED |

### Behavior

- The session must be active.
- Skipped nodes cannot generate lessons.
- Incomplete nodes require completed prerequisites.
- Completed nodes remain reviewable during active sessions.
- Lesson generation uses the shared structured LLM client.
- Session and graph versions are revalidated after asynchronous generation.
- Failed or stale generated results are not cached.
- Lesson retrieval does not complete a node or create assessment evidence.

### Cache Semantics

Cache key: `(session_id, goal_version, node_id)`.

Graph-only replanning does not invalidate existing cached lessons.

Cached content is returned only when the requested node remains eligible.

The cache is process-local and does not survive backend restarts. Concurrent cache misses may trigger duplicate provider requests.

### Frontend Integration

- Display a loading state while generating a lesson.
- Allow retry after LESSON_GENERATION_FAILED.
- Refresh authoritative session state after stale-version errors.
- Do not display lessons for skipped or locked nodes.
- Do not automatically mark nodes completed after lesson retrieval.
- Ignore outdated responses when the user changes the selected node.

### Verification

| Test Suite | Result |
|---|---|
| Generator unit tests | 17/17 PASS |
| HTTP integration tests | 18/18 PASS |
| Full backend regression | 249/249 PASS |
| Live DeepSeek generation | PASS |
| Cache preservation after GPS replanning | PASS |

### Observed Latency

| Operation | Latency |
|---|---|
| Initial generation | 3.057s |
| Cached retrieval | Approximately 0.001s |
| Cached retrieval after replanning | Approximately 0.001s |

Observed cache speedup: 2146.9x.

These measurements represent a single local smoke test, not a production performance benchmark.

### Known Limitations

- Process-local, unbounded lesson cache.
- No concurrent request deduplication.
- Credential redaction is heuristic.
- Full cross-module browser E2E verification remains pending.
