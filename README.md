# MSME Negotiator AI

MSME Negotiator AI is a procurement workspace for small and medium-sized businesses. It combines supplier and deal tracking with an AI-assisted negotiation workflow and a persistent, per-business Hindsight memory bank. It is designed to help a buyer use prior prices and supplier outcomes as evidence when evaluating a new quote.

The application generates recommendations and supplier-message drafts; it does **not** send offers, approve purchases, or make external commitments. A human must review and act on every recommendation.

## Problem

Smaller procurement teams often negotiate through email and messaging without a durable record of quote history, concessions, payment terms, and delivery outcomes. As a result, a supplier's new offer can be difficult to compare with past agreements, and knowledge can be lost between deals or team members.

## Solution

The application stores business and deal records in PostgreSQL and retains negotiation context in an isolated Hindsight bank for each business. During a new negotiation, it recalls supplier history, supplies relevant evidence to a configured language model, and returns a proposed counteroffer, reasoning, risk assessment, and draft reply. Deal outcomes can then be recorded and retained as future context.

## Features

- Business workspaces with negotiation preferences and price-tolerance settings.
- Supplier profiles, reliability information, deal records, and negotiation transcripts.
- AI-assisted quote analysis with a counteroffer ladder, reasoning, risk level, evidence, and a draft supplier reply.
- Hindsight bank provisioning, retention, recall, reflection, memory inspection, and operation audit logs.
- A Two-Deal demonstration: retain a ₹100 quote / ₹90 final outcome, then analyze a new quote in a separate session using recalled history. The second deal's recommendation is generated at run time.
- Dashboard, savings reports, CSV export, and a deterministic counteroffer simulator.
- Human-controlled workflow: recommendations are not automatically sent or accepted.

## Architecture

```text
React + TypeScript frontend
        │ JSON API (workspace headers)
        ▼
FastAPI backend ── SQLAlchemy async ── PostgreSQL
        ├──────── Hindsight client ─── Hindsight memory service
        └──────── LLM service ──────── Groq / Gemini / OpenRouter
```

The Docker Compose stack runs PostgreSQL, Hindsight, and the FastAPI backend. The Vite frontend is run separately for development or built as static assets. See [System Architecture](docs/ARCHITECTURE.md) for the component and workflow details.

## Technology

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide icons.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy async, Alembic dependencies.
- **Transactional storage:** PostgreSQL (SQLite is used by isolated tests).
- **Long-term memory:** Hindsight server and `hindsight-client`.
- **Negotiation inference:** Groq by default; Gemini and OpenRouter are also represented in the backend configuration.
- **Local orchestration:** Docker Compose.

## Hindsight integration

The backend provisions a bank identified by each business's `hindsight_bank_id`. It retains business preferences, deal outcomes, and quote-analysis events with supplier/deal tags and metadata. Negotiation analysis calls Hindsight recall and reflection before asking the configured LLM to create a strategy. Retrieved memory items and the extracted previous price are returned with the analysis and shown in the Two-Deal Demo and Memory pages.

Memory failures are reported as service errors. When Hindsight's reflection or retention is specifically blocked by a provider rate limit, the agent can continue with actual recalled memory and reports a degraded status; it does not pretend the failed operation succeeded. Hindsight's configured language-model provider can have its own rate and token quotas. See [Hindsight Integration](docs/HINDSIGHT_INTEGRATION.md).

## Requirements

- Docker Desktop with Docker Compose v2.
- Node.js 20+ and npm for the frontend.
- Python 3.11+ for local backend development.
- A Groq API key for the default configuration. Optional Gemini or OpenRouter credentials may be used if the backend provider is changed.

## Environment configuration

Copy the safe templates and set credentials locally:

```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

Add your provider key to the local environment file. Do not commit `.env` files, API keys, real database passwords, or production secrets. The examples contain placeholders and local-development defaults only. Replace `WORKSPACE_AUTH_SECRET` and database credentials with strong private values before any non-local deployment; do not expose this development application directly to the public internet without production-grade authentication and deployment hardening.

See [Environment Setup](docs/ENVIRONMENT_SETUP.md) for provider and backend settings.

## Run with Docker Compose

From the project root:

```powershell
docker compose up --build -d
docker compose ps
```

Services:

- FastAPI: <http://localhost:8000> (OpenAPI UI: <http://localhost:8000/docs>)
- Hindsight: <http://localhost:8888>
- PostgreSQL: `localhost:5432`

Start the frontend in a separate terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open <http://localhost:5173>. To stop the Compose services, run `docker compose down`. Persistent database and Hindsight data are held in named Docker volumes and are not removed by that command.

For local backend setup and troubleshooting, see [Installation Guide](docs/INSTALLATION.md).

## Testing

Build and type-check the frontend:

```powershell
cd frontend
npm.cmd run build
```

Run the deterministic backend suite (SQLite test database and a persistent test double for Hindsight):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_live_integrations.py
```

Live integration tests use configured PostgreSQL, Hindsight, and provider credentials and may consume provider quota:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests/test_live_integrations.py
```

Live API tests should be treated separately from deterministic tests: authentication failures, provider outages, and quota exhaustion are external service limitations, not evidence that an integration test passed. See [Testing & Verification](docs/TESTING_REPORT.md).

## Two-Deal demonstration

1. Start Docker Compose and the frontend, then open the **Two-Deal Demo** tab.
2. Run **Execute & Retain Deal #1**. The demonstration records the ₹100 quote, ₹80 target, and ₹90 final negotiated price in PostgreSQL and asks Hindsight to retain the deal outcome.
3. Enter a new quote for Deal #2 (₹110 by default) and run its analysis. The second request creates a new negotiation session, recalls supplier history from Hindsight, and asks the configured LLM for a new recommendation; the outcome is not preset.
4. Inspect the returned memory text, prior negotiated price, reflection, reasoning, recommendation, and pipeline statuses in the page.

The demo's first deal is a fixed teaching example; Deal #2's recommendation requires working Hindsight retrieval and LLM inference. It is not proof of a real supplier agreement. The CLI alternative and expected checks are documented in [Demo Script](docs/DEMO_SCRIPT.md).

## API

Business-scoped endpoints use `X-Business-Id` and `X-Business-Key` headers. The API includes business, supplier, deal, negotiation, memory, reporting, health, and demo routes. See the [REST API Reference](docs/API.md) and interactive OpenAPI UI at `/docs`.

## Screenshots

Screenshots have not been captured for this project yet. Add genuine captures here when available:

- Dashboard
- Negotiation workspace
- Two-Deal Hindsight demonstration
- Memory analytics

## Future enhancements

- Production-grade user authentication, authorization, and auditable workspace membership.
- Browser-based end-to-end tests for key workflows and responsive layouts.
- CI checks for type/build, deterministic backend tests, dependency checks, and secret scanning.
- Provider quota dashboards and operational alerting.
- Human approval and purchasing-system integrations, with explicit controls before any external action.

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Hindsight Integration](docs/HINDSIGHT_INTEGRATION.md)
- [Memory Architecture](docs/MEMORY_ARCHITECTURE.md)
- [Environment Setup](docs/ENVIRONMENT_SETUP.md)
- [Installation Guide](docs/INSTALLATION.md)
- [REST API Reference](docs/API.md)
- [Testing & Verification Report](docs/TESTING_REPORT.md)
- [Live Demo Script](docs/DEMO_SCRIPT.md)
- [Hackathon Article](docs/HACKATHON_ARTICLE.md)
- [LinkedIn Announcement](docs/LINKEDIN_POST.md)
- [Short Video Script](docs/VIDEO_SCRIPT.md)
