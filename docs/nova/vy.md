\# Vy — Nova Usage



\## VY-001: Initial graph validator

\- Date: 2026-12-26

\- Tool: Nova CLI 1.0.23

\- Purpose: Validate initial graphs against learning contracts.

\- Files:

&#x20; - backend/app/discovery/validators.py

&#x20; - backend/tests/test\_discovery\_validators.py

\- Validation: node count, unique IDs, prerequisites, cycles,

&#x20; contract/version consistency, required nodes and learning budget.

\- Follow-up: reject empty required nodes and reserve >= total budget.

\- Verification: Initial manual run: 15 targeted tests passed,

&#x20; 30 backend tests passed. After follow-up changes, Nova reported

&#x20; targeted and full backend verification PASS.

\- Incident: Initial verification blocked by missing venv;

&#x20; resolved by installing requirements. Nova System Error required restart.

\- Commit: pending



\## VY-002: Shared DeepSeek LLM client

\- Date: 2026-12-26

\- Tool: Nova CLI 1.0.23

\- Purpose: Implement the shared async structured-output client.

\- Changes: LLM client, dependencies, env template, offline tests.

\- Follow-up: Safe initialization, cleanup and cancellation handling.

\- Manual addition: backend/smoke\_llm.py.

\- Verification: 16 client tests passed; 64 backend tests passed.

\- Live verification: deepseek-flash returned PASS: {"status":"ok"}.

\- Limitation: Feature-level generation and E2E remain to be tested.



\## VY-003: Discovery, Diagnose and Contract APIs

\- Tool: Nova CLI 1.0.23

\- Changes: discovery/router.py and tests/test\_discovery\_api.py.

\- Verification: 9 Discovery API tests passed; 73 backend tests passed.

\- Live test: Photography Contract returned HTTP 200.

\- Reviewed: 5-node DAG, required learning 19 minutes within

&#x20; 22-minute learning budget; public response excludes private fields.

\- Limitation: Live Discovery/Diagnose and Contract-to-Session

&#x20; integration not yet verified. Session endpoint absent locally.

