# Installation & Setup Guide

## Prerequisites

- **Python**: 3.11+ (verified on Python 3.14.3)
- **Node.js**: 20+ (verified on Node v24.14.0 / npm 11.9.0)
- **PostgreSQL**: 15 or 16 (local or Docker)
- **Hindsight**: Local Hindsight server (`http://localhost:8888`) or Hindsight Cloud (`https://api.hindsight.ai`) with API key
- **Groq API key**: Create one at [console.groq.com/keys](https://console.groq.com/keys). Groq is the required provider for both negotiation reasoning and the default local Hindsight configuration.

---

## Option A: Local Development Setup (Windows PowerShell)

### 1. Configure Environment Variables

For Docker Compose, create the root environment file and add your Groq API key:

```powershell
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in the root `.env`. Compose passes this key to both the backend and Hindsight by default. The backend also loads the root `.env` when launched from `backend/`. For local development outside Compose, create the service environment files:

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

For a locally launched backend, use the root `.env` as the key source. The backend-specific `.env` can hold other local settings:
```env
LLM_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-120b
```

### 2. Install & Run Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Install & Run Frontend

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`.

---

## Option B: Docker Compose Stack (PostgreSQL + Hindsight + Backend)

Ensure `.env` at the repository root sets `GROQ_API_KEY`:

```powershell
docker compose up --build -d
```

Services started:
- **PostgreSQL**: `localhost:5432` (`msme_negotiator`)
- **Hindsight API**: `localhost:8888`
- **FastAPI Backend**: `localhost:8000` (API docs at `http://localhost:8000/docs`)

Then run the frontend locally (`cd frontend; npm.cmd run dev`) or build static assets (`npm.cmd run build`).

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Frontend typecheck & production build:

```powershell
cd frontend
npm.cmd run build
```
