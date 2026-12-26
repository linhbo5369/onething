# OneThing — Nova CLI Usage

## Environment

- Event: Build With Nova 2.0
- Project: OneThing
- Nova CLI: v1.0.23
- Team members: Linh, Vy, Oanh

## Usage Log

| Task | Member | Purpose | Result | Verification |
|---|---|---|---|---|
| 001 | Linh | Inspect repository and propose bootstrap plan | Plan created; request processing errors occurred during approval | No implementation confirmed |
| 001A | Linh | Generate FastAPI backend scaffold | Implemented using Nova | pytest: 1 passed; server startup successful |
| 001B | Linh | Generate React frontend scaffold | Implemented using Nova | Build, ESLint and Vitest passed through manual verification |

## Incident Log

- Nova returned System Error twice during Task 001 approval.
- Restarting Nova restored basic request processing.
- Task 001 was split into smaller tasks.
- Backend verification was initially blocked by missing dependencies.
- Frontend verification was reported as failed by Nova, but manual build, lint and tests passed.

## Evidence Guidelines

Each member should record:

- Date and time
- Task ID and purpose
- Prompt or prompt summary
- Files changed by Nova
- Manual changes, if any
- Test results
- Related commit hash
- Screenshot evidence with sensitive information redacted

Do not include API keys, credentials or private session data.
