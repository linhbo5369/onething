# NOVA CLI Usage Log — Module C

## 1. Project Information

- **Project:** OneThing
- **Contributor:** Oanh
- **Module:** Practice & Evidence / DevOps
- **Branch:** `feat/oanh-practice-evidence`
- **Pull Request:** #8
- **Development date:** December 26, 2026
- **AI development tool:** NOVA CLI v1.0.23
- **Environment:** Windows, PowerShell, VS Code, Python 3.12, React and TypeScript

## 2. Development Workflow

NOVA CLI was used for implementation, API integration, regression testing, and frontend integration.

Each task was scoped to specific files and requirements. Generated changes were reviewed and verified locally before being committed.

The workflow was:

1. Define the task and acceptance criteria.
2. Provide relevant repository context to NOVA.
3. Review generated changes.
4. Run targeted tests and regression tests.
5. Resolve implementation or verification issues.
6. Commit and push verified changes.

## 3. NOVA-Assisted Tasks

### N01 — Git Simulator Test Feasibility

**Objective:** Validate the selective Git commit workflow using the existing fixture and grading criteria.

**NOVA contribution:**
- Inspected the Git fixture and evidence schemas.
- Identified missing simulator and grader interfaces.
- Proposed a deterministic test scenario.
- Avoided creating a misleading test when the required interfaces were unavailable.

**Outcome:** Requirements clarified. No implementation changes were made during this task.

**Screenshot:** `Screenshot 2026-12-26 104626.png`

### N02 — Teach-back Validation Tests

**Objective:** Verify structured teach-back evaluation against stored success criteria.

**NOVA contribution:**
- Created `backend/tests/test_teach_back.py`.
- Covered reordered, missing, extra, and duplicate criterion IDs.
- Tested failed criteria and blank feedback validation.

**Related commit:** `1ced97f`

**Screenshots:** 11:10:40–11:10:04 capture group (filenames 111040–111104).

### N03 — Versioned Git Sandbox API Integration

**Objective:** Connect the deterministic Git simulator and grader to the backend API.

**NOVA contribution:**
- Implemented the Git action endpoint.
- Added version-aware practice state storage.
- Integrated Git grading into the assessment endpoint.
- Generated linked Evidence and Proof of Learning records.
- Added API regression tests.

**Affected files:**
- `backend/app/evidence/router.py`
- `backend/app/store.py`
- `backend/tests/test_git_api.py`

**Verification:**
- Targeted Git API tests: 17 passed.
- Backend regression: 73 passed.

NOVA encountered a Python environment issue and exhausted its session quota during verification. The implementation was subsequently verified using the project's Python virtual environment.

**Commit:** `cef55b5`

**Screenshots:** 134404–134605.

### N04 — Evidence Frontend Integration

**Objective:** Prepare Git Sandbox and MCQ components for Learning Workspace integration.

**NOVA contribution:**
- Added optional `onAssessed` callbacks.
- Reused the shared ProofDetails component.
- Implemented stale-challenge handling.
- Added callback and error-handling regression tests.

**Affected files:**
- `GitSandbox.tsx`
- `McqChallenge.tsx`
- `GitSandbox.test.tsx`
- `McqChallenge.test.tsx`

NOVA encountered a System Error after generating changes. Its session history and diff were recovered using NOVA CLI commands. The changes were reviewed and asynchronous test assertions were corrected locally.

**Verification:** 26 frontend tests passed, with successful lint and production build.

**Commit:** `df5cc6f`

**Screenshots:** 155418 and 161229–161845.

### N05 — NOVA Usage Monitoring

NOVA CLI usage statistics were inspected to manage the remaining development quota.

**Screenshot:** 162620.

### N06 — Evidence and Session Lifecycle Integration

**Objective:** Ensure practice and assessment requests respect the server-side session lifecycle.

**NOVA contribution:**
- Integrated SessionService validation into Evidence endpoints.
- Rejected expired and completed sessions.
- Synchronized structured lifecycle error codes.
- Updated successful assessment behavior to complete the session.
- Added challenge and goal version metadata to practice initialization.

**Affected files:**
- `backend/app/evidence/router.py`
- `backend/app/learning/service.py`
- `backend/tests/test_git_api.py`
- `backend/tests/test_mcq_assessment.py`

**Verification:** 126 backend tests passed.

**Commit:** `6dff17f`

**Screenshots:** 163447–163550.

### N07 — Frontend Lifecycle Error Synchronization

**Objective:** Align Evidence frontend behavior with backend lifecycle errors.

**NOVA contribution:**
- Recognized `STALE_GOAL_VERSION` and `CHALLENGE_MISMATCH`.
- Preserved backward compatibility with existing error codes.
- Allowed recovery from `SESSION_NOT_ACTIVE` without permanently locking the challenge.
- Added focused regression tests.

**Verification:**
- Frontend: 30 tests passed.
- ESLint: passed.
- Production build: passed.

NOVA's browser verification was unavailable because Playwright was not installed. Browser-based E2E verification remained pending.

**Commit:** `1140e70`

**Screenshots:** 170427 and 170442.

### N08 — Evidence Lifecycle Integration Tests

**Objective:** Verify interactions between Learning Session Lifecycle and Evidence through actual HTTP endpoints.

**NOVA contribution:**
- Created `backend/tests/test_evidence_lifecycle.py`.
- Added isolated-store integration tests.
- Used deterministic time instead of real-time delays.
- Tested expired-session rejection.
- Tested completed-session rejection and proof retrieval.
- Tested extension, practice preservation, and assessment continuation.

NOVA reported verification failure. The generated tests were subsequently executed directly using the project's virtual environment, where all three passed.

**Verification:**
- New integration tests: 3 passed.
- Full backend regression: 129 passed.

**Commit:** `81fdb01`

**Screenshots:** 171612–171629.

## 4. Final Verification Before Module C PR

| Verification | Result |
|---|---|
| Backend tests | 129 passed |
| Frontend tests | 30 passed |
| Combined automated tests | 159 passed |
| ESLint | Passed |
| TypeScript and Vite build | Passed |
| Git working tree | Clean |

One existing Starlette/AnyIO deprecation warning remained.

## 5. NOVA's Contribution to OneThing

NOVA contributed to the implementation and verification of:

- Version-aware Git Sandbox APIs.
- Server-side deterministic assessment integration.
- Evidence and Proof of Learning generation.
- Learning Workspace component callbacks.
- Session lifecycle validation.
- Frontend error handling.
- Automated integration and regression tests.

These contributions support OneThing's core objective: helping learners demonstrate measurable learning outcomes rather than simply consuming educational content.

## 6. Remaining Integration Work

- Learning GPS replan preservation verification.
- Workspace and Discovery integration.
- Full product end-to-end testing.
- Final integrated Docker smoke test.

The results above represent the verified Module C baseline before full team integration.

## 7. Supporting Evidence

Original NOVA CLI screenshots are retained separately in `NOVA_Evidence.zip`.

The archive contains 47 screenshots documenting prompts, generated changes, session recovery, usage monitoring, and verification results.

### N09 — Cross-Module Replan Preservation Integration Test

**Objective:** Verify that Learning GPS replanning preserves existing Git practice state, assessment evidence, and proof records.

**NOVA CLI contribution:**
- Generated a cross-module HTTP integration test.
- Reused the existing isolated store and deterministic session lifecycle fixture.
- Added checks for graph version changes, optional node skipping, practice preservation, and continued assessment.

**Modified file:**
- `backend/tests/test_evidence_lifecycle.py`

**Verification and recovery:**
- NOVA CLI reached its session usage limit before completing verification.
- Local pytest execution identified incorrect assertions referencing fields outside the public session response schema.
- The assertions were corrected during local review.
- Preservation checks were strengthened with deep-copy snapshots, direct graph node status validation, and proof retrieval immediately after replanning.

**Final result:**
- Evidence lifecycle integration tests: 4/4 passed.
- Backend regression: 215/215 passed.
- Existing production code remained unchanged.
- Commit: `79b087a`
- Pull request: #11
- Target branch: `feat/linh-learning-gps`

**Engineering outcome:** Learning GPS can replan an active learning session without losing previous practice progress or assessment evidence. Learners can continue practicing, complete the assessment, and retrieve earlier proof records.

## N10 — Deployment Security: Rate Limiting

**Date:** 2026-12-26
**Branch:** `feat/oanh-deployment-security`
**Commit:** `3c6d1fd`

### Objective

Protect LLM-backed endpoints from excessive requests during public deployment.

### NOVA contribution

- Implemented configurable sliding-window rate limiting.
- Added thread-safe request accounting and bounded client tracking.
- Protected Discovery, Diagnose, Contract, and Dynamic Lesson endpoints.
- Generated automated tests for rate limiting and configuration validation.

### Verification

- Dedicated rate limiter tests: 10 passed.
- Full backend regression at this milestone: 269 passed.
- Runtime HTTP verification completed in N13.

### Limitations

- Rate limiting is process-local.
- Client identification behind the production reverse proxy requires deployment verification.

---

## N11 — Deployment Security: Concurrency Protection

**Date:** 2026-12-26
**Branch:** `feat/oanh-deployment-security`
**Commit:** `c02ffee`

### Objective

Limit simultaneous LLM operations and prevent excessive concurrent provider usage.

### NOVA contribution

- Implemented a thread-safe, process-wide concurrency guard.
- Integrated slot acquisition and release into the shared LLM client.
- Preserved slot ownership during retries and provider cleanup.
- Generated concurrency and configuration tests.

### Human verification and debugging

- Identified an order-dependent startup test caused by Python module caching.
- Corrected the test using isolated module loading based on the existing rate limiter test pattern.
- Verified slot release after success, failure, and cancellation.

### Limitations

- Concurrency protection applies to a single server process.
- Production behavior must be verified with the final deployment configuration.

---

## N12 — Deployment Security: Global LLM Budget

**Date:** 2026-12-26
**Branch:** `feat/oanh-deployment-security`
**Commit:** `b31a4a7`

### Objective

Limit total provider attempts to reduce uncontrolled API usage during the demo.

### NOVA contribution

- Implemented a thread-safe global provider-attempt counter.
- Added configurable budget validation.
- Integrated budget consumption immediately before each provider call.
- Included retry attempts in budget accounting.
- Generated 10 dedicated budget tests.

### Verification

- Dedicated budget tests: 10 passed.
- Combined LLM and security tests: 42 passed.
- Full backend regression: 285 passed.

### NOVA verification issue

NOVA's verifier interpreted the instruction about manual testing as the literal command `pytest manually`.

The verifier reported FAILED, although the correct module-form test command successfully passed all 10 budget tests.

Independent local verification confirmed the implementation.

### Limitations

- The budget counts provider attempts, not monetary cost.
- The counter resets when the server process restarts.
- A dedicated runtime API key and provider-side spending controls remain recommended.

---

## N13 — Manual Security Regression and Runtime Verification

**Date:** 2026-12-26
**Commit tested:** `b31a4a7`

### Verification results

| Check | Result |
|---|---|
| Backend regression | 285 passed |
| Frontend regression | 30 passed |
| Frontend lint | PASS |
| Frontend production build | PASS |
| Python dependency check | PASS |
| Git working tree | Clean |
| Runtime startup | PASS |
| Runtime rate limiting | PASS |
| Health endpoint availability | PASS |

### Runtime test configuration

- Deployment security enabled.
- Rate limit: 3 requests per 60 seconds.
- Maximum concurrent LLM operations: 2.
- Global provider-attempt budget: 5.

### HTTP smoke test

| Request | Expected | Actual |
|---|---|---|
| GET /health | 200 | 200 |
| POST /api/discover #1 | 422 | 422 |
| POST /api/discover #2 | 422 | 422 |
| POST /api/discover #3 | 422 | 422 |
| POST /api/discover #4 | 429 | 429 |
| GET /health | 200 | 200 |

The rate-limited response included `Retry-After: 60` and the safe error code `RATE_LIMIT_EXCEEDED`.

Invalid request bodies were used to avoid real provider calls.

### Remaining work

- Demo access gate.
- Final security integration verification.
- Production reverse-proxy verification.
- Final Docker build and deployment readiness review.

Public deployment has not yet been performed.