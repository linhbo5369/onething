# NOVA CLI Usage Log — Module B

## 1. Project Information

- Project: OneThing
- Event: Build With NOVA 2.0
- Track: AI for Everyday Life
- Contributor: Linh Bui
- Role: Team Lead, Learning GPS, Learning Workspace and Integration
- Development dates: December 26–27, 2026
- NOVA CLI version: 1.0.23
- Environment: Windows, PowerShell, VS Code, Python 3.12, React and TypeScript

## 2. Development Workflow

NOVA CLI assisted the development of OneThing through focused implementation tasks, repository inspection, debugging, code review and automated testing.

The development workflow consisted of:

1. Define requirements and acceptance criteria.
2. Provide relevant repository context and integration constraints.
3. Review proposed implementation plans.
4. Inspect generated changes.
5. Run targeted tests and regression suites.
6. Resolve implementation and verification issues.
7. Commit verified changes and integrate through reviewed pull requests.

Human review and independent verification remained important throughout development.

## 3. Development Milestones

The following milestones document Module B development and related engineering checkpoints. Commit references identify the resulting project changes; they do not imply that every line was generated automatically by NOVA.

### B01 — Project Bootstrap and Shared Foundations

**Objective:** Establish a consistent development environment and shared interfaces for all three contributors.

**NOVA contribution:**

- Assisted repository inspection and bootstrap planning.
- Generated the initial FastAPI backend scaffold.
- Generated the initial React frontend scaffold.

**Related engineering work:**

- Shared Pydantic schemas and TypeScript API contracts.
- Public response models excluding private grading fields.
- Shared in-memory state management.

**Related commits:**

- `6943279` — Monorepo bootstrap.
- `1803d5f` — Shared in-memory store.
- `b82797c` — Shared schema and API contract synchronization.

**Verification:** Backend startup, frontend build, lint and initial automated tests passed.

### B02 — Learning Session Lifecycle

**Objective:** Establish server-authoritative learning sessions with consistent time and progress management.

**Implementation scope:**

- Session creation and retrieval.
- Server-side deadlines and expiration.
- Knowledge node completion.
- Session extension.
- Goal and graph version validation.
- Structured lifecycle errors.

**Related commit:** `7e79c22`

**Engineering outcome:** Learning progress and available time are managed through a consistent session lifecycle rather than relying solely on frontend state.

### B05 — Adaptive Learning GPS

**Objective:** Adapt learning paths to changing time constraints while preserving essential knowledge.

**Implementation scope:**

- Required-node prerequisite closure.
- Remaining learning budget calculation.
- Assessment time reservation.
- Deterministic optional-node prioritization.
- Replanning and time-extension recommendations.
- Preservation of completed learning progress.

**Related commit:** `17299a1`

**Engineering outcome:** Learning paths can adapt without requiring an additional LLM call for each planning decision.

The planner uses a deterministic heuristic rather than claiming globally optimal learning outcomes.

### B06 — Dynamic Lesson Generation

**Objective:** Generate focused learning content for the current knowledge node.

**Implementation scope:**

- Structured lesson generation.
- Session and knowledge-node context.
- Lesson explanations, examples and key takeaways.
- Session-scoped lesson caching.
- Eligibility and version validation.
- Safe generation error handling.

**Related commits:**

- `3f23c06` — Dynamic lesson generator and cache.
- `d7b107e` — Dynamic lesson API integration.

**Engineering outcome:** Learners receive focused lesson content while repeated requests can reuse previously generated lessons.

### B07 — Learning Workspace

**Objective:** Integrate learning sessions, knowledge graphs, lessons and assessment into a unified workspace.

**NOVA-assisted development and related implementation:**

- Session API integration and frontend state management.
- Dynamic knowledge graph visualization.
- Session timer and Learning GPS controls.
- Dynamic lesson integration.
- Knowledge node completion.
- Assessment integration and proof navigation.
- Regression tests for frontend behavior.

**Related commits:**

- `58f57e4` — Workspace foundation.
- `8dea57c` — Knowledge graph, timer and Learning GPS.
- `4c26c20` — Dynamic lesson integration.
- `51e36d5` — Assessment and proof navigation.
- `2083629` — Assessment integration tests.

**Recovery and verification:**

Some NOVA tasks encountered system errors or incomplete verification. Generated changes were inspected, recovered where available, corrected when necessary and independently tested.

### B08 — Workspace Presentation and Integration

**Objective:** Improve usability and consistency without expanding the core product scope.

**Implementation scope:**

- Compact prerequisite-aware graph visualization.
- Clearer completed, active and locked node states.
- Improved workspace layout and timer presentation.
- Readable lesson explanations and code examples.
- Consistent practice and assessment layout.
- Structured lesson-generation formatting instructions.

**Related commits:**

- `e9b39fe` — Workspace presentation.
- `d118d73` — Compact graph and node states.
- `8e8aac4` — Workspace and lesson presentation refinement.

**Verification at the workspace milestone:**

- Backend tests: 344 passed.
- Frontend tests: 142 passed.
- Frontend lint: passed.
- Production build: passed.

These results represent a development checkpoint, not the final integrated release.

### B09 — Difficulty-Aware Learning GPS

**Objective:** Make learner difficulty feedback meaningful within the existing adaptive planning system.

**NOVA-assisted implementation:**

- Connected difficulty feedback to the selected node's mastery estimate.
- Preserved existing goal and graph version checks.
- Improved explanations for changed and unchanged learning paths.
- Preserved assessment time and required knowledge constraints.
- Clarified required-node progress in the knowledge graph.
- Added backend and frontend regression tests.

**Related commit:** `c953522`

**Pull request:** #22

**Verification at this checkpoint:**

- Targeted tests: 26 passed.
- Backend regression: 348 passed.
- Frontend regression: 150 passed.
- Combined automated tests: 498 passed.
- Frontend lint: passed.
- Production build: passed.

**Limitations:**

- Mastery adjustments are heuristic.
- Difficulty feedback does not necessarily change the selected learning path.
- Integrated visual verification remained pending at this checkpoint.

## 4. Development Incidents and Recovery

During development, NOVA CLI encountered intermittent system errors and verification interruptions.

The team addressed these incidents by:

- Dividing larger tasks into smaller implementation milestones.
- Inspecting existing changes before resuming work.
- Recovering available session output and repository diffs.
- Running tests directly in the project's configured environments.
- Correcting implementation and test issues through human review.
- Avoiding unnecessary scope expansion.

Incomplete NOVA verification was not treated as successful implementation without independent checks.

## 5. NOVA's Contribution to OneThing

NOVA CLI supported the engineering workflow behind OneThing's central product objective:

**Make every learning minute count.**

Its contributions helped establish the application foundations and develop the time-aware learning experience, including adaptive planning, session management, dynamic lessons and the integrated learning workspace.

The application combines AI-generated learning content with deterministic planning and structured assessment.

NOVA CLI is a development tool. DeepSeek is the application's runtime LLM provider.

## 6. Supporting Evidence

Development evidence includes:

- NOVA CLI task sessions and available screenshots.
- Related Git commits and pull requests.
- Automated test results.
- Local implementation and integration verification.

Sensitive credentials, API keys and private session data are excluded from public documentation.

Final release verification is tracked separately from individual development checkpoints.