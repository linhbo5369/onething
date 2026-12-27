# OneThing.

> **Make every learning minute count.**

**15 minutes. 30 minutes. 60 minutes.**

One goal. An adaptive learning path. Real evidence of what you've learned.

OneThing is a **time-constrained adaptive learning workspace** that transforms short periods of available time into focused, goal-oriented learning experiences.

Built for **Build With Nova 2.0 — Everyday Life**.

---

## The Problem

Imagine having 30 minutes before your next class.

You want to learn something meaningful, but you don't know where to start, what to prioritize, or how much you can realistically achieve.

Traditional courses often require hours of commitment. Conversational AI can answer questions, but learners still need to organize their learning, manage their time, and evaluate their own progress.

Three questions remain:

- What can I realistically learn in the time I have?
- What should I prioritize when time becomes limited?
- How do I know what I have actually learned?

Most learning platforms ask you to make time for learning.

**OneThing makes learning fit the time you already have.**

## Our Solution

OneThing combines AI-generated learning experiences, deterministic time-aware planning, and interactive assessment.

Rather than presenting an entire course, OneThing helps learners define a focused goal, build a personalized knowledge graph, adapt their learning path, and demonstrate their learning outcomes.

The goal is not to learn everything.

**The goal is to make the most of the time you have.**

## How It Works

| Stage | Experience |
|---|---|
| Discover | Explore meaningful learning goals based on your curiosity and available time. |
| Contract | Agree on a focused learning goal and measurable success criteria. |
| Plan | Generate a structured knowledge graph with prerequisite relationships. |
| Learn | Study AI-generated explanations, examples, and key takeaways. |
| Adapt | Replan your learning journey when time becomes limited or learning feels difficult. |
| Practice | Demonstrate your understanding through an interactive assessment. |
| Prove | Receive a Proof of Learning record based on assessment results. |

## Our Three Core Innovations

### 1. Dynamic Knowledge Graph

Learning is more than a list of topics.

OneThing represents learning content as a directed acyclic graph, where nodes represent knowledge units and edges represent prerequisite relationships.

Each node includes:

- Estimated learning duration.
- Importance.
- Estimated mastery.
- Prerequisites.
- Learning status.
- Required or optional classification.

The graph provides a structured foundation for personalized, time-aware learning.

### 2. Learning GPS

A navigation system recalculates your route when circumstances change.

Why shouldn't learning do the same?

Learning GPS adapts the learning path according to the learner's remaining time, knowledge priorities, and estimated mastery.

It protects required knowledge and prerequisite dependencies while reserving time for assessment.

When the available time becomes insufficient, OneThing can defer optional content or suggest an extension rather than silently removing essential knowledge.

The optional-node priority heuristic is:

`priority = importance × (1 - mastery_estimate) / estimated_minutes`

The planner:

1. Calculates the remaining learning budget after reserving assessment time.
2. Protects required nodes and their prerequisite closure.
3. Preserves completed learning progress.
4. Prioritizes optional nodes according to their learning value and estimated cost.
5. Produces a feasible learning path or recommends additional time.

The planner is deterministic and does not require an additional LLM call.

### 3. Universal Proof of Learning

Time spent learning is not necessarily evidence of learning.

OneThing connects the agreed learning goal to an interactive assessment and produces a Proof of Learning record.

The MVP supports two assessment formats:

**Git Sandbox**

A simulated Git environment where learners can create and switch branches, stage and unstage files, and create commits.

The assessment evaluates the resulting repository state against predefined success criteria.

**Multiple-Choice Assessment**

AI-generated questions with server-side answer validation, feedback, and retry support.

Both formats produce structured assessment evidence through a shared Proof of Learning system.

Proof records represent performance against the session's agreed assessment criteria, not professional certification.

## What Makes OneThing Different?

| Dimension | Typical conversational AI workflow | OneThing |
|---|---|---|
| Starting point | A question or topic | A topic, goal, and time budget |
| Learning structure | Conversation | Prerequisite-aware knowledge graph |
| Time management | Managed by the learner | Time-aware Learning GPS |
| Changing constraints | Manual adjustment | Adaptive replanning |
| Learning objective | Flexible conversation | Explicit Learning Contract |
| Assessment | Conversational feedback | Structured, server-side evaluation |
| Outcome | Conversation history | Proof of Learning |

OneThing's distinguishing approach is the combination of time constraints, adaptive planning, and measurable learning outcomes within a single focused session.

## System Architecture

```mermaid
flowchart TD
    U[Learner: Topic + Available Time]
    D[AI Discovery]
    C[Learning Contract]
    G[Dynamic Knowledge Graph]
    W[Learning Workspace]
    T[Time and Difficulty Feedback]
    GPS[Deterministic Learning GPS]
    L[AI Lesson Generation]
    A[Universal Assessment]
    M[Multiple-Choice Assessment]
    S[Git Sandbox]
    P[Proof of Learning]

    U --> D --> C --> G --> W
    W --> L
    W --> T --> GPS
    G --> GPS
    GPS --> W
    W --> A
    A --> M
    A --> S
    M --> P
    S --> P

    classDef core fill:#D0EBEC,stroke:#8BBFC3,color:#202020
    class C,G,GPS,P core
```

### Engineering Principles

- **AI for generation:** Discovery, learning goals, knowledge graphs, lessons, and assessment content.
- **Deterministic logic for constraints:** Time budgets, prerequisite validation, session lifecycle, and replanning.
- **Structured assessment for evidence:** Server-side grading against agreed success criteria.
- **Version-aware state:** Goal and graph versions help detect stale requests.
- **Separation of public and private data:** Public API responses exclude private grading fields and correct-answer identifiers.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS v4 |
| Backend | FastAPI, Python 3.12 |
| Data validation | Pydantic |
| AI runtime | DeepSeek through an asynchronous structured-output client |
| Learning planner | Custom deterministic graph-based algorithm |
| State management | In-memory backend store and React state |
| Testing | pytest, Vitest |
| Containerization | Docker |
| AI development tool | NOVA CLI v1.0.23 |

## Built with NOVA

NOVA CLI was used throughout the hackathon to assist implementation, debugging, integration, and automated testing.

Our development workflow was:

1. Define a focused task and acceptance criteria.
2. Provide repository context and implementation constraints to NOVA.
3. Review generated changes.
4. Run targeted tests and full regression suites.
5. Correct implementation or verification issues when necessary.
6. Commit reviewed changes through pull requests.

### NOVA Contributions

| Contributor | NOVA-assisted development |
|---|---|
| Linh | Project bootstrap, learning lifecycle, Learning GPS, lesson integration, Learning Workspace, and difficulty-feedback adaptation |
| Vy | Graph validation, shared LLM client, Discovery and Contract APIs |
| Oanh | Git Sandbox integration, assessment, evidence, lifecycle tests, and deployment security |

NOVA-assisted changes were reviewed and verified by team members. Manual implementation and debugging were used when necessary.

Detailed development logs:

- [Project NOVA Usage](docs/NOVA_USAGE.md)
- [Discovery and LLM Development](docs/nova/vy.md)
- [Practice, Evidence and DevOps](docs/nova/practice-evidence-devops.md)

NOVA was our AI development tool. DeepSeek is used by the application at runtime to generate learning content.

## Engineering and Reliability

OneThing includes automated tests covering:

- Knowledge graph validation and prerequisite constraints.
- Learning GPS planning and time-budget feasibility.
- Session creation, expiration, extension, and completion.
- Goal and graph version validation.
- Dynamic lesson generation and caching.
- Git Sandbox operations.
- Assessment and evidence generation.
- Preservation of practice state and evidence during replanning.
- Frontend components and API integration.
- Deployment security controls.

### Demo Security

Configurable deployment protections include:

- Shared demo access authentication.
- Rate limiting for LLM-backed endpoints.
- Concurrent LLM operation limits.
- A global provider-attempt budget.
- Server-side API key configuration.
- Public response schemas that exclude private grading fields.

These controls are designed for a controlled hackathon demonstration, not a complete production authentication and authorization system.

## Quick Start

### Prerequisites

- Git
- Python 3.12
- Node.js 24
- npm
- An LLM provider API key for live AI generation

### Clone the Repository

```powershell
git clone https://github.com/linhbo5369/onething.git
cd onething
```

### Backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (!(Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Configure your local `backend/.env`:

```dotenv
LLM_API_KEY=your_provider_api_key
LLM_MODEL=deepseek-flash
LLM_BASE_URL=https://api.deepseek.com

DEPLOYMENT_SECURITY_ENABLED=false
DEMO_ACCESS_ENABLED=false
```

Use the model identifier supported by your provider account.

Never commit API keys or local environment files.

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Backend: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### Frontend

Open another terminal at the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: http://localhost:5173

Vite proxies API requests to the local FastAPI backend.

### Environment Variables

See [backend/.env.example](backend/.env.example) for the complete configuration template.

| Variable | Purpose |
|---|---|
| LLM_API_KEY | Server-side provider credentials |
| LLM_MODEL | Runtime model identifier |
| LLM_BASE_URL | Provider API base URL |
| DEPLOYMENT_SECURITY_ENABLED | Enable LLM protection controls |
| LLM_MAX_CONCURRENT_REQUESTS | Maximum concurrent LLM operations |
| LLM_GLOBAL_REQUEST_BUDGET | Maximum provider attempts per process |
| LLM_RATE_LIMIT_REQUESTS | Request limit per configured window |
| LLM_RATE_LIMIT_WINDOW_SECONDS | Rate-limit window duration |
| DEMO_ACCESS_ENABLED | Enable shared demo authentication |
| DEMO_ACCESS_USERNAME | Demo access username |
| DEMO_ACCESS_PASSWORD | Demo access password |

### Run Tests

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend:

```powershell
cd frontend
npm ci
npm run test -- --run
npm run lint
npm run build
```

## Demo Scenarios

### Scenario 1 — Learn Selective Git Commits

A learner has 30 minutes to understand how to commit selected changes without accidentally including unrelated files.

OneThing demonstrates:

- Focused learning goal.
- Prerequisite-aware knowledge graph.
- Time-aware replanning.
- Interactive Git practice.
- Structured assessment evidence.

### Scenario 2 — Learn Something New

A learner enters a different topic and defines a short learning session.

OneThing generates a learning goal, knowledge graph, lesson content, and a supported assessment.

This scenario demonstrates that the learning architecture is not limited to Git.

Fixture-based demonstrations and live AI-generated content must be clearly distinguished.

## Demo Scope & Validation

- **Live AI workflow:** Discovery, Contract Generation, Dynamic Lessons, MCQ Assessment, and Proof of Learning were successfully validated on the deployed Render application.
- **Interactive Git Sandbox:** Branch management, staging, selective commits, and evidence-based assessment are demonstrated using a controlled local Git fixture.
- **Adaptive Learning GPS:** Replanning and preservation of learning goals, practice state, and assessment evidence are covered by automated integration tests.
- **Release validation:** All 502 automated tests passed (350 backend and 152 frontend), together with linting, dependency checks, and production build verification.

The product demonstration combines live AI-generated learning experiences with deterministic Git practice scenarios to showcase adaptive learning and reliable assessment.

## Current MVP Limitations

OneThing is a hackathon MVP with deliberately constrained scope.

- Sessions and proof records use in-memory storage and are lost when the backend restarts.
- Mastery estimates and difficulty adjustments are heuristic, not scientifically calibrated measurements.
- The planner prioritizes feasible learning paths but does not guarantee globally optimal learning outcomes.
- Git Sandbox simulates selected Git operations rather than executing commands against a real repository.
- Multiple-choice assessment provides limited evidence of broader competence.
- Full diagnostic onboarding and teach-back assessment are not part of the released learning flow.
- LLM-generated content may contain errors and depends on provider availability.
- Deployment protection counters are process-local.
- Shared demo authentication does not provide individual account ownership.
- Proof of Learning is assessment evidence, not an accredited credential.

## Future Direction

- Evidence-driven mastery estimation.
- Adaptive learning-duration prediction.
- Richer diagnostic and teach-back assessments.
- Additional interactive practice environments.
- Persistent learning history.
- Individual learner accounts.
- Evaluation with real learners.

## Team

| Member | Responsibility |
|---|---|
| Linh | Team Lead, Learning Session Lifecycle, Learning GPS, Learning Workspace, Integration |
| Vy | AI Discovery, Learning Contract, Initial Graph, LLM Integration, UI Design |
| Oanh | Interactive Practice, Assessment, Evidence, Testing, DevOps |

## Project Documentation

- [API Contract](docs/api_contract.md)
- [NOVA Usage](docs/NOVA_USAGE.md)
- [Learning GPS and Workspace — Linh](docs/nova/linh.md)
- [Discovery and Learning Contract — Vy](docs/nova/vy.md)
- [Practice, Evidence and DevOps — Oanh](docs/nova/practice-evidence-devops.md)

---

You don't need an entire afternoon to learn something meaningful.

Sometimes, all you have is 30 minutes.

**OneThing helps you make them count.**

**OneThing. Make every learning minute count.**