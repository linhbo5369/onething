# OneThing

> Learn one meaningful thing in one focused session.

OneThing is an adaptive learning workspace that helps learners discover what to learn, define an achievable goal, adapt their learning path, and demonstrate what they can actually do.

Built for Build With Nova 2.0.

## Core Features

- Discovery and BlindSpot
- Learning Contract
- Dynamic Knowledge Graph
- Learning GPS
- Continue Learning
- Interactive Practice
- Proof of Learning

## Team

| Member | Responsibility |
|---|---|
| Linh | Team Lead, Learning Workspace, Learning GPS, Integration |
| Vy | Discovery, Contract, Initial Graph, UI Design |
| Oanh | Practice, Assessment, Evidence, DevOps |

## Tech Stack

- React, TypeScript, Vite
- Tailwind CSS v4
- FastAPI, Pydantic
- Python 3.12
- Node.js 24
- Vitest, pytest
- Nova CLI

## Prerequisites

- Git
- Node.js 24.x
- Python 3.12.x
- npm
- VS Code (recommended)
- Nova CLI

## Local Development

Clone the repository:

```powershell
git clone https://github.com/linhbo5369/onething.git
cd onething
```

### Backend — Option A: Python and pip

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Backend — Option B: uv

```powershell
cd backend
uv venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Choose only one backend setup option. Do not overwrite an existing .env file containing your local configuration.

Backend: http://127.0.0.1:8000

Swagger: http://127.0.0.1:8000/docs

Health check: http://127.0.0.1:8000/health

### Frontend

Open a separate terminal at the repository root.

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: http://localhost:5173

Vite proxies /api requests to the local FastAPI backend.

## Environment Variables

See backend/.env.example.

- LLM_API_KEY: server-side provider API key
- LLM_MODEL: provider model identifier
- DEMO_MODE: fixture-based development mode

LLM integration and environment loading are not yet implemented in the bootstrap.

Never commit API keys or local .env files.

## Testing

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend:

```powershell
cd frontend
npm run build
npm run lint
npm test
```

## Team Workflow

- main: reviewed and integrated code
- feat/vy-discovery
- feat/linh-learning-gps
- feat/oanh-practice-evidence

Do not push directly to main.

Use pull requests and review shared-file changes before merging.

## Shared Resources

- docs/api_contract.md
- docs/NOVA_USAGE.md
- backend/app/schemas/
- frontend/src/shared/api/
- fixtures/

## Demo Fixtures

- Git: selective commit in 30 minutes
- LLM: explain core concepts in 15 minutes
- Ocean: open-ended topic discovery

Fixture responses must be labelled and must not be presented as live AI output.

## Development Status

Bootstrap phase. Domain endpoints and product features are under development.

The MVP uses in-memory state and does not preserve sessions across backend restarts.
