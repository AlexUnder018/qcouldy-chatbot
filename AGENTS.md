# AGENTS.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Project Overview

AI ChatBot — a full-stack web app with a local LLM-powered assistant using Ollama. The backend is FastAPI (Python 3.12), the frontend is React 19 + TypeScript, and everything runs via Docker Compose (6 services: frontend, api, worker, postgres, redis, ollama). The LLM model is `qwen2.5:1.5b`.

## Build & Run

```bash
# Start all services
docker compose up --build -d

# Load the Ollama model (required on first run)
docker compose exec api bash /app/scripts/setup_ollama.sh

# Apply DB migrations (runs automatically on api start, but can be done manually)
docker compose exec api alembic upgrade head
```

- Frontend: http://localhost:3000
- API / Swagger docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Testing

All tests run inside the Docker `api` container against a `chatbot_test` database (auto-created from `chatbot`). Tests use `pytest` with `asyncio_mode = auto`.

```bash
# Run all tests
docker compose exec api pytest tests/ -v

# Run a specific test file
docker compose exec api pytest tests/test_auth.py -v

# Run a single test
docker compose exec api pytest tests/test_auth.py::test_login_success -v

# With coverage
docker compose exec api pytest tests/ --cov=. --cov-report=html

# Or via the bundled script
docker compose exec api bash /app/scripts/run_tests.sh
```

External services (Ollama, Redis) are mocked in unit tests. The test database URL is derived by replacing `/chatbot` with `/chatbot_test` in `DATABASE_URL`. Test fixtures are in `backend/tests/conftest.py`.

## Linting / Type Checking

Frontend:
```bash
# Inside the frontend container or locally with node_modules
npm run lint        # eslint
npm run build       # includes tsc type-check
```

There is no configured linter for the backend Python code.

## Database Migrations

Alembic is used for PostgreSQL schema migrations. The config is in `backend/alembic.ini` and migration scripts live in `backend/alembic/`.

```bash
# Create a new migration after model changes
docker compose exec api alembic revision --autogenerate -m "description"

# Apply migrations
docker compose exec api alembic upgrade head
```

## Architecture

### Backend layered structure (`backend/`)

The backend follows a strict 4-layer architecture: **API → Services → Providers → DB**.

- **`api/`** — FastAPI routers. Handles HTTP, validation, auth dependencies. Does not contain business logic.
- **`services/`** — Business logic layer. `MessageService` orchestrates sending messages and dispatching Celery tasks. `FAQService` handles RAG-lite search. `CacheService` manages Redis conversation caching (120s TTL). `AuthService` and `ConversationService` handle their respective domains.
- **`providers/`** — External integrations. `OllamaProvider` wraps the Ollama `/api/chat` endpoint with retry (exponential backoff: 1s, 2s, 4s) and timeout handling.
- **`db/`** — SQLAlchemy async models and session setup. `Base` in `db/base.py` provides `id` (UUID) and `created_at` to all models. Four tables: `users`, `conversations`, `messages`, `faq_items`.
- **`schemas/`** — Pydantic v2 request/response DTOs.
- **`core/`** — Configuration (`Settings` via pydantic-settings + `.env`), JWT security, Celery app setup, FastAPI dependencies (`get_db`, `get_current_user`, `require_admin`), logging.
- **`workers/`** — Celery tasks. `generate_reply` is the main task that runs `asyncio.run()` to execute the async generation flow.

### Message generation flow

This is the core async flow and the most important to understand:

1. `POST /conversations/{id}/messages` → `MessageService.send_message()` creates a user message (status=`done`) and an assistant message (status=`queued`), then dispatches `generate_reply.delay(message_id)` via Celery.
2. The Celery worker picks up the task in `workers/tasks.py:process_reply_task()`:
   - Idempotency check (skip if already `done`)
   - Status → `processing`
   - Gather conversation context from cache or DB (last 20 messages, complete user-assistant pairs only)
   - Fetch latest user message separately
   - Search relevant FAQ items via `FAQService` (ILIKE search)
   - Build LLM prompt: system message (+ FAQ context if found) → history → current user message
   - Call `OllamaProvider.generate()` (with retry)
   - Update message: content, status=`done`, latency_ms
   - Cache the updated conversation context in Redis
3. Frontend polls for status updates until `done`.

### Frontend (`frontend/src/`)

React 19 + TypeScript + Vite. Uses TanStack Query for data fetching, react-router-dom for routing, Tailwind CSS + shadcn/ui components.

- **`context/AuthContext.tsx`** — JWT auth state, stores tokens in localStorage.
- **`lib/api.ts`** — Axios instance with auto-refresh interceptor on 401.
- **`pages/`** — `LoginPage`, `ConversationsPage`, `ChatPage`.
- **`types/index.ts`** — Shared TypeScript type definitions.

Routes: `/login`, `/` (conversations list), `/chat/:id` (chat view).

## Key Configuration

All backend settings come from environment variables (see `backend/.env`). Key values:
- `DATABASE_URL` — PostgreSQL async connection string (uses `asyncpg` driver)
- `REDIS_URL` — Used for both Celery broker and cache
- `OLLAMA_BASE_URL` / `OLLAMA_MODEL` — Ollama endpoint and model name
- `JWT_SECRET_KEY` — JWT signing key

## Conventions

- All DB models inherit from `db.base.Base` which provides UUID `id` and `created_at` fields.
- API endpoints use FastAPI dependency injection: `get_db` for sessions, `get_current_user` / `require_admin` for auth.
- Services are instantiated per-request with the DB session: `svc = MessageService(db)`.
- Message statuses: `queued` → `processing` → `done` | `failed`.
- User roles: `user` and `admin`. Admin routes use the `require_admin` dependency.
- The Celery worker runs synchronous tasks that internally call `asyncio.run()` for async DB/HTTP operations.
