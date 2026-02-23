# Architecture Overview

## Archit ectural Diagram

```
┌─────────────┐
│   Browser   │
│  (React UI) │
└──────┬──────┘
       │ HTTP/REST
       ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                         │
│  ┌────────────┐  ┌──────────────┐  ┌───────────────────┐   │
│  │  API Layer │──│  Services    │──│  Providers        │   │
│  │  (Routes)  │  │  (Business)  │  │  (Ollama, Cache)  │   │
│  └────────────┘  └──────────────┘  └───────────────────┘   │
└──────┬────────────────────┬──────────────────────┬──────────┘
       │                     │                       │
       │ Celery Task         │ DB Access             │ HTTP
       ▼                     ▼                       ▼
┌─────────────┐      ┌──────────────┐      ┌──────────────┐
│    Redis    │      │  PostgreSQL  │      │    Ollama    │
│  (Queue +   │      │   (Data)     │      │   (LLM)      │
│   Cache)    │      └──────────────┘      └──────────────┘
└──────┬──────┘
       │ Consume
       ▼
┌─────────────┐
│   Celery    │
│   Worker    │
└─────────────┘
```

## Tech Stack

### Frontend
- **React 19** - UI framework
- **TypeScript** - Type safety
- **TanStack Query** - Data fetching & caching
- **React Router** - Client-side routing
- **Tailwind CSS + shadcn/ui** - Styling

### Backend
- **FastAPI** - Web framework
- **Python 3.12** - Language
- **Pydantic v2** - Data validation
- **SQLAlchemy (async)** - ORM
- **Alembic** - Database migrations
- **Celery** - Task queue
- **JWT** - Authentication

### Infrastructure
- **PostgreSQL 16** - Primary database
- **Redis 7** - Cache & queue broker
- **Ollama** - Local LLM (qwen2.5:1.5b)
- **Docker Compose** - Orchestration

## Backend Architecture

The backend follows a strict **4-layer architecture**:

```
┌──────────────────────────────────────────────────────────┐
│                  API Layer (api/)                        │
│  - FastAPI routes                                         │
│  - HTTP request/response handling                        │
│  - Input validation (Pydantic)                           │
│  - Authentication dependencies                           │
└────────────────┬─────────────────────────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────────────────────────┐
│              Services Layer (services/)                  │
│  - Business logic                                         │
│  - MessageService: orchestrates message flow             │
│  - FAQService: RAG-lite search & formatting              │
│  - CacheService: Redis operations (120s TTL)             │
│  - AuthService: user authentication                      │
│  - ConversationService: conversation management          │
└────────────────┬─────────────────────────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────────────────────────┐
│             Providers Layer (providers/)                 │
│  - External service integrations                         │
│  - OllamaProvider: LLM API calls with retry              │
│    - Exponential backoff: 1s, 2s, 4s                     │
│    - Timeout handling (60s)                              │
└────────────────┬─────────────────────────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────────────────────────┐
│                Database Layer (db/)                       │
│  - SQLAlchemy async models                                │
│  - Session management                                     │
│  - Database schema                                        │
└──────────────────────────────────────────────────────────┘
```

### Key Design Principles

1. **Separation of Concerns**: Each layer has a single responsibility
2. **Dependency Injection**: Services receive database sessions via DI
3. **Async First**: All database and HTTP operations are async
4. **No Business Logic in Routes**: API routes only handle HTTP concerns
5. **Provider Pattern**: External services wrapped in provider classes

## Message Generation Flow

This is the **core flow** of the application - how user messages become assistant responses.

```
┌──────────┐                                                               
│  User    │                                                               
│  Types   │                                                               
│  Message │                                                               
└────┬─────┘                                                               
     │                                                                      
     │ POST /conversations/{id}/messages                                   
     ▼                                                                      
┌─────────────────────────────────────────────────────────────────┐       
│  Step 1: API Route (api/messages.py)                            │       
│  ────────────────────────────────────────────────────────────   │       
│  1. Validate request (text, temperature)                        │       
│  2. Check user authentication                                   │       
│  3. Call MessageService.send_message()                          │       
│  4. Return {message_id, status: "queued"}                       │       
└───────────────────────┬─────────────────────────────────────────┘       
                        │                                                  
                        ▼                                                  
┌─────────────────────────────────────────────────────────────────┐       
│  Step 2: MessageService (services/message_service.py)           │       
│  ──────────────────────────────────────────────────────────────  │       
│  1. Create user message → DB (status: done, content: user text) │       
│  2. Create assistant message → DB (status: queued, content: "")  │       
│  3. Dispatch Celery task: generate_reply(assistant_message_id)  │       
│  4. Return assistant message                                     │       
└───────────────────────┬─────────────────────────────────────────┘       
                        │                                                  
                        │ Celery Task Queue (Redis)                       
                        ▼                                                  
┌─────────────────────────────────────────────────────────────────┐       
│  Step 3: Celery Worker (workers/tasks.py)                       │       
│  ──────────────────────────────────────────────────────────────  │       
│  Task: generate_reply(message_id)                                │       
│                                                                   │       
│  A. Fetch message from DB                                        │       
│  B. Idempotency check: if status=="done" → skip                 │       
│  C. Update status → "processing"                                 │       
│  D. Gather conversation context (last 20 messages, pairs only)   │       
│  E. Try cache first (Redis with 120s TTL)                        │       
│  F. Get latest user message                                      │       
│  G. Search FAQ (RAG-lite) - keyword-based ILIKE search          │       
│  H. Build LLM prompt:                                            │       
│     - System: "You are a helpful assistant"                      │       
│     - Context: FAQ items (if found)                              │       
│     - History: last N message pairs                              │       
│     - User: current message                                      │       
│  I. Call OllamaProvider.generate()                               │       
│  J. Update message: content, status="done", latency_ms           │       
│  K. Cache updated conversation context                           │       
└───────────────────────┬─────────────────────────────────────────┘       
                        │                                                  
                        ▼                                                  
┌─────────────────────────────────────────────────────────────────┐       
│  Step 4: Ollama Provider (providers/ollama_provider.py)         │       
│  ──────────────────────────────────────────────────────────────  │       
│  1. POST http://ollama:11434/api/chat                            │       
│  2. Retry on failure (exponential backoff: 1s, 2s, 4s)          │       
│  3. Timeout after 60s                                            │       
│  4. Parse response & calculate latency                           │       
│  5. Return (text, latency_ms)                                    │       
└───────────────────────┬─────────────────────────────────────────┘       
                        │                                                  
                        ▼                                                  
┌─────────────────────────────────────────────────────────────────┐       
│  Step 5: Database Update                                         │       
│  ──────────────────────────────────────────────────────────────  │       
│  - message.content = "Generated response"                        │       
│  - message.status = "done"                                       │       
│  - message.latency_ms = 2500                                     │       
│  - message.provider = "ollama"                                   │       
└───────────────────────┬─────────────────────────────────────────┘       
                        │                                                  
                        ▼                                                  
┌─────────────────────────────────────────────────────────────────┐       
│  Step 6: Frontend Polling                                        │       
│  ──────────────────────────────────────────────────────────────  │       
│  - GET /messages/{message_id} every 2 seconds                    │       
│  - Display status: queued → processing → done                    │       
│  - Show assistant response when done                             │       
└─────────────────────────────────────────────────────────────────┘       
```

### Timing Example

```
Time  │ What's Happening
──────┼────────────────────────────────────────────────────────
0ms   │ User clicks "Send"
50ms  │ POST /messages returns {message_id, status: "queued"}
100ms │ Worker picks up task, status → "processing"
500ms │ Worker fetching context, searching FAQ
600ms │ Ollama receives request
3100ms│ Ollama returns response (2.5s generation)
3200ms│ Worker updates DB: status → "done"
3300ms│ Frontend polls, sees "done", displays response
```

## RAG-Lite Implementation

**RAG** (Retrieval-Augmented Generation) = enhancing LLM with external knowledge.

Our **RAG-lite** is a simplified version using PostgreSQL text search:

### How It Works

```
User Query: "How can I find a therapist?"
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│  Step 1: Extract Keywords                                 │
│  ───────────────────────────────────────────────────────  │
│  - Split query into words                                 │
│  - Remove stop words (a, the, is, can, I, ...)          │
│  - Result: ["find", "therapist"]                          │
└─────────────────────────┬────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│  Step 2: Database Search (FAQ Service)                    │
│  ───────────────────────────────────────────────────────  │
│  SELECT * FROM faq_items                                  │
│  WHERE                                                     │
│    title ILIKE '%find%' OR content ILIKE '%find%' OR      │
│    title ILIKE '%therapist%' OR content ILIKE '%therapist%'│
│  LIMIT 6                                                   │
└─────────────────────────┬────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│  Step 3: Relevance Scoring                                │
│  ───────────────────────────────────────────────────────  │
│  For each FAQ item:                                        │
│    score = count("find") + count("therapist")             │
│  Sort by score DESC, take top 3                           │
└─────────────────────────┬────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│  Step 4: Format Context                                    │
│  ───────────────────────────────────────────────────────  │
│  Build string:                                             │
│  "Here is relevant information from our knowledge base:   │
│   1. How can I find a mental health professional?         │
│      [content]                                             │
│   2. What treatment options are available?                │
│      [content]"                                            │
└─────────────────────────┬────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│  Step 5: Add to System Prompt                             │
│  ───────────────────────────────────────────────────────  │
│  System: "You are a helpful assistant.                    │
│           [FAQ context inserted here]"                     │
│  User: "How can I find a therapist?"                      │
│  → Ollama generates answer using FAQ knowledge            │
└──────────────────────────────────────────────────────────┘
```

### Example FAQ Entry

```python
FAQItem(
    title="How can I find a mental health professional for myself or my child?",
    content="Feeling comfortable with the professional you or your child is 
             working with is critical to the success of the treatment...",
    tags="therapist, counsellor, psychiatrist, professional"
)
```

### Search Performance

- **98 FAQ items** loaded from Mental Health FAQ CSV
- **Average search time**: < 50ms
- **Keyword matching**: More robust than exact phrase matching
- **Top 3 results**: Balanced between relevance and context window

### Limitations & Future Improvements

Current (RAG-lite):
- ✅ Simple & fast
- ✅ No external dependencies
- ✅ Works with existing PostgreSQL
- ❌ Keyword-based (not semantic)
- ❌ Limited to exact word matches

Future (True RAG):
- Use **sentence-transformers** for embeddings
- Store vectors in **pgvector** extension
- **Cosine similarity** search
- Better semantic understanding

## Redis Caching Strategy

### Purpose

Reduce database load by caching hot conversation contexts.

### Implementation

```python
class CacheService:
    TTL = 120  # 2 minutes
    
    async def get_conversation_context(conversation_id):
        key = f"conversation:{conversation_id}:context"
        # Returns List[Dict] or None

    async def set_conversation_context(conversation_id, messages):
        key = f"conversation:{conversation_id}:context"
        # Stores JSON with 120s TTL

    async def invalidate_conversation(conversation_id):
        # Delete cache on new message
```

### Cache Flow

```
┌─────────────────────────────────────────────────────────┐
│  Worker needs conversation context                       │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
                   Check Redis
                        │
           ┌────────────┴────────────┐
           │                         │
      Cache HIT                 Cache MISS
           │                         │
           ▼                         ▼
    Return cached          Query PostgreSQL
    messages               (last 20 messages)
           │                         │
           │                         ▼
           │                  Cache in Redis
           │                  (120s TTL)
           │                         │
           └────────────┬────────────┘
                        │
                        ▼
                 Use context for
                 LLM generation
                        │
                        ▼
              Update cache with
              new response
```

### Cache Hit Rate

Expected performance:
- **First message**: MISS (no cache)
- **Follow-up messages**: HIT (if within 2 minutes)
- **After 2 minutes**: MISS → refresh

Benefits:
- Reduces DB queries by ~70% for active conversations
- Faster response times (5-10ms vs 50-100ms)
- Lower PostgreSQL load

## Authentication & Authorization

### JWT Token Flow

```
┌──────────┐
│  User    │
│  Enters  │
│  Creds   │
└────┬─────┘
     │
     │ POST /api/auth/login
     ▼
┌─────────────────────────────────────────────┐
│  AuthService.login()                         │
│  ─────────────────────────────────────────  │
│  1. Find user by email                       │
│  2. Verify password (bcrypt)                 │
│  3. Generate tokens:                         │
│     - access_token (15min)                   │
│     - refresh_token (7days)                  │
│  4. Return {access_token, refresh_token}     │
└───────────────────┬─────────────────────────┘
                    │
                    ▼
              Store tokens in
              localStorage
                    │
                    ▼
        ┌───────────────────────┐
        │  Subsequent Requests   │
        │  ───────────────────  │
        │  Header:               │
        │  Authorization:        │
        │  Bearer {access_token} │
        └───────────┬───────────┘
                    │
                    ▼
        get_current_user() dependency
                    │
           ┌────────┴────────┐
           │                 │
       Valid Token      Expired/Invalid
           │                 │
           ▼                 ▼
    Proceed with       401 Unauthorized
    request            (Frontend auto-refreshes)
```

### Roles

- **user**: Default role, can manage own conversations
- **admin**: Can create/manage FAQ items

### Token Refresh

Frontend automatically refreshes tokens:
```typescript
// api.ts interceptor
if (error.response?.status === 401) {
  const newToken = await refreshAccessToken();
  // Retry original request
}
```

## Database Schema

### Entity Relationship

```
users
├── id (PK, UUID)
├── email (unique, indexed)
├── password_hash
├── role (user|admin)
└── created_at

conversations
├── id (PK, UUID)
├── owner_user_id (FK → users.id)
├── title (nullable)
└── created_at

messages
├── id (PK, UUID)
├── conversation_id (FK → conversations.id)
├── role (user|assistant)
├── content (text)
├── status (queued|processing|done|failed)
├── provider (ollama)
├── latency_ms (nullable)
├── error (nullable)
└── created_at

faq_items
├── id (PK, UUID)
├── title (indexed for search)
├── content (text)
├── tags (nullable)
├── created_at
└── updated_at
```

### Relationships

```
users (1) ──< (N) conversations
conversations (1) ──< (N) messages
```

### Indexes

- `users.email` - Unique index for login
- `faq_items.title` - For RAG search performance
- All foreign keys automatically indexed

## Error Handling & Reliability

### Message Status Flow

```
queued → processing → done
                   ↘
                    failed
```

### Worker Idempotency

```python
async def process_reply_task(message_id):
    message = get_message(message_id)
    
    # Idempotency check
    if message.status == "done":
        logger.info("Already processed, skipping")
        return
    
    # Process...
```

Prevents duplicate generation if task runs twice.

### Ollama Provider Retry Logic

```python
max_retries = 3
backoff = [1, 2, 4]  # seconds

for attempt in range(max_retries):
    try:
        response = await http_post(ollama_url)
        return response
    except Timeout:
        if attempt < max_retries - 1:
            await asyncio.sleep(backoff[attempt])
        else:
            raise
```

### Frontend Retry UI

If message status becomes `failed`:
- Display error message
- Show "Retry" button
- Retry creates a NEW user message (not reprocessing old one)

## Logging & Observability

### Structured JSON Logging

```json
{
  "timestamp": "2026-02-23T12:34:56Z",
  "level": "INFO",
  "message": "Generated reply",
  "context": {
    "message_id": "uuid",
    "conversation_id": "uuid",
    "user_id": "uuid",
    "latency_ms": 2500,
    "faq_items_found": 3,
    "status": "done"
  }
}
```

### Key Metrics Logged

- Request/response times
- FAQ search hits/misses
- Cache hits/misses
- Ollama generation latency
- Worker task processing time
- Error rates

### Health Check Endpoint

```
GET /health
→ {
    "status": "ok",
    "db": true,
    "redis": true,
    "ollama": true
  }
```

Checks:
- PostgreSQL connection
- Redis connection
- Ollama availability

## Deployment

### Docker Compose Services

```yaml
services:
  frontend:  # React app (port 3000)
  api:       # FastAPI (port 8000)
  worker:    # Celery worker
  postgres:  # Database (port 5432)
  redis:     # Cache + queue (port 6379)
  ollama:    # LLM (port 11434)
```

### Environment Configuration

All configuration via `.env`:
```
DATABASE_URL=postgresql+asyncpg://...
REDIS_URL=redis://...
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=qwen2.5:1.5b
JWT_SECRET_KEY=<secret>
JWT_ALGORITHM=HS256
```

### First-Time Setup

```bash
# 1. Start all services
docker compose up --build -d

# 2. Load Ollama model
docker compose exec api bash /app/scripts/setup_ollama.sh

# 3. Apply database migrations (auto-runs on api start)
docker compose exec api alembic upgrade head

# 4. Load FAQ data
docker cp Mental_Health_FAQ.csv chatbot-api-1:/app/
docker compose exec api bash /app/scripts/load_mental_health_faq.sh
```

## Security Considerations

### Implemented

✅ Password hashing (bcrypt)
✅ JWT token authentication
✅ Role-based access control
✅ SQL injection protection (ORM)
✅ Input validation (Pydantic)
✅ CORS configuration

### Production Recommendations

- Use HTTPS/TLS
- Rotate JWT secret keys
- Rate limiting
- API key for Ollama (if exposed)
- Database connection encryption
- Container security scanning

## Performance Characteristics

### Expected Latencies

- **Auth (login)**: 50-100ms
- **Create conversation**: 20-50ms
- **Send message (API)**: 50-100ms
- **FAQ search**: 10-50ms
- **Ollama generation**: 1.5-4s (depends on model & prompt)
- **Total user wait**: 2-5s (from send to display)

### Scalability Limits

Current architecture (single machine):
- **Users**: 100-500 concurrent
- **Messages/second**: 10-20
- **Bottleneck**: Ollama (CPU/GPU bound)

To scale:
- Horizontal scaling of API & workers (stateless)
- Ollama cluster or cloud LLM (for > 50 concurrent users)
- Database read replicas

## Testing Strategy

### Test Coverage

```
tests/
├── test_auth.py              # JWT, login, register
├── test_conversations.py     # CRUD operations
├── test_messages.py          # Message flow
├── test_faq.py               # FAQ search & API
├── test_cache.py             # Redis caching
├── test_ollama_provider.py   # LLM provider (mocked)
└── test_worker_idempotency.py # Worker reliability
```

### Testing Approach

- **Unit tests**: Services, providers (mocked dependencies)
- **Integration tests**: API endpoints (test database)
- **Database**: Auto-created `chatbot_test` database
- **Mocks**: Ollama responses, Redis (where needed)

### Running Tests

```bash
docker compose exec api pytest tests/ -v
# Or
docker compose exec api bash /app/scripts/run_tests.sh
```

Target: **>80% coverage** of core business logic.

## Future Enhancements

### MVP++

- [ ] SSE streaming (real-time response generation)
- [ ] Message editing
- [ ] Conversation search
- [ ] Export conversation as PDF/Markdown
- [ ] User settings (temperature, model selection)

### Advanced RAG

- [ ] Vector embeddings (sentence-transformers)
- [ ] pgvector for semantic search
- [ ] Multiple knowledge sources
- [ ] Document upload & indexing
- [ ] Hybrid search (keyword + semantic)

### Production Features

- [ ] Prometheus metrics
- [ ] Grafana dashboards
- [ ] Distributed tracing (OpenTelemetry)
- [ ] Kubernetes deployment
- [ ] CI/CD pipeline
- [ ] Automated backups

## Conclusion

This architecture balances:
- **Simplicity**: Easy to understand and modify
- **Reliability**: Idempotency, retries, error handling
- **Performance**: Caching, async operations
- **Maintainability**: Clear separation of concerns
- **Deployability**: Single-command Docker Compose setup

The system is production-ready for small-to-medium deployments and provides a solid foundation for future enhancements.
