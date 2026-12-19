# Environment Setup Reference

## 1. Environment Files (Never Commit `.env`)

`.gitignore` excludes environment files, virtual environments, dependency folders, build output, and local databases.

Groq is the only provider configured by this project setup. For Docker Compose, copy the root template to `.env`; `GROQ_API_KEY` is shared with both the backend and Hindsight. A separate Hindsight API key is only needed when using Hindsight Cloud.

### Backend (`backend/.env` from `backend/.env.example`)

| Variable | Description | Example / Default |
| :--- | :--- | :--- |
| `DATABASE_URL` | Primary PostgreSQL async connection string | `postgresql+asyncpg://postgres:postgres@localhost:5432/msme_negotiator` |
| `HINDSIGHT_BASE_URL` | Hindsight server URL (Docker or Cloud) | `http://localhost:8888` |
| `HINDSIGHT_API_KEY` | Required for Hindsight Cloud (`https://api.hindsight.ai`) | *(secret)* |
| `LLM_PROVIDER` | Negotiation provider | `groq` |
| `GROQ_API_KEY` | Groq API key used by the backend and local Hindsight | *(secret)* |
| `GROQ_MODEL` | Groq model ID; verify availability with the live Groq API | `openai/gpt-oss-120b` |
| `GROQ_BASE_URL` | Groq API origin; the SDK adds `/openai/v1` | `https://api.groq.com` |
| `HINDSIGHT_API_LLM_PROVIDER` | Hindsight internal LLM provider | `groq` |
| `HINDSIGHT_API_LLM_MODEL` | Model used by Hindsight's internal LLM | `openai/gpt-oss-120b` |
| `HINDSIGHT_API_LLM_GROQ_SERVICE_TIER` | Groq service tier for Hindsight; `on_demand` avoids unavailable `auto` tier | `on_demand` |
| `WORKSPACE_AUTH_SECRET` | HMAC secret for `X-Business-Key` workspace isolation | *(secret)* |

### Frontend (`frontend/.env` from `frontend/.env.example`)

| Variable | Description | Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | FastAPI backend URL (never store secrets here) | `http://localhost:8000` |

---

## 2. Reasoning Model Compatibility (`openai/gpt-oss-120b`, `qwen/qwen3-32b`)

Groq reasoning models require `reasoning_format="parsed"` or `"hidden"` when combined with `response_format={"type": "json_object"}`. `GroqService` automatically sets `reasoning_format="parsed"` for `openai/gpt-oss-*` and `qwen/qwen3-*` models.
