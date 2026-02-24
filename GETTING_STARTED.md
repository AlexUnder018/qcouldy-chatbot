# Complete Setup & Launch Guide

This guide provides comprehensive step-by-step instructions for launching and testing the AI ChatBot.

## 📋 System Requirements

### Required Software
- **Docker**: v20.10+ ([Install Docker](https://docs.docker.com/get-docker/))
- **Docker Compose**: v2.0+ (included with Docker Desktop)
- **Operating System**: macOS, Linux, or Windows with WSL2

### Hardware Requirements
- **RAM**: 8GB minimum (Ollama LLM requires ~2-3GB)
- **Disk Space**: 5GB free (Docker images + model)
- **CPU**: 2+ cores recommended

### Network Requirements
- **Free Ports**: 3000, 8000, 5432, 6379, 11434
- **Internet**: Required for initial setup (downloading images & model)

## 🚀 Step 1: Clone & Start Services (3-5 minutes)

### 1.1 Clone Repository

```bash
# Clone from GitLab
git clone https://gitlab.com/qcloudy/intern/chatbot.git
cd chatbot

# Check you're in the right directory
ls -la
# Should see: docker-compose.yml, backend/, frontend/, docs/, etc.
```

### 1.2 Start All Services

```bash
# Start all 6 services in detached mode
docker compose up --build -d

# This will:
# 1. Build custom images (api, worker, frontend) - ~2-3 minutes first time
# 2. Pull base images (postgres, redis, ollama) - ~1-2 minutes
# 3. Start all containers
# 4. Run database migrations automatically
```

**Expected Output**:
```
[+] Building 45.3s (32/32) FINISHED
[+] Running 6/6
 ✔ Container chatbot-postgres-1   Started
 ✔ Container chatbot-redis-1      Started
 ✔ Container chatbot-ollama-1     Started
 ✔ Container chatbot-api-1        Started
 ✔ Container chatbot-worker-1     Started
 ✔ Container chatbot-frontend-1   Started
```

### 1.3 Verify Services Status

```bash
# Check all services are running
docker compose ps

# Expected output (all services "Up"):
# NAME                  STATUS                    PORTS
# chatbot-api-1         Up X minutes              0.0.0.0:8000->8000/tcp
# chatbot-frontend-1    Up X minutes              0.0.0.0:3000->3000/tcp
# chatbot-ollama-1      Up X minutes              0.0.0.0:11434->11434/tcp
# chatbot-postgres-1    Up X minutes (healthy)    0.0.0.0:5432->5432/tcp
# chatbot-redis-1       Up X minutes (healthy)    0.0.0.0:6379->6379/tcp
# chatbot-worker-1      Up X minutes
```

**Troubleshooting**:

If any service shows "Exit" or "Restarting":

```bash
# View logs for the problematic service
docker compose logs api        # Backend API logs
docker compose logs frontend   # Frontend logs
docker compose logs ollama     # Ollama LLM logs

# Common issues:
# - Port already in use: Stop other services using ports 3000/8000/5432/6379/11434
# - Out of memory: Ensure at least 8GB RAM available
# - Docker not running: Start Docker Desktop

# Restart specific service
docker compose restart api

# Full restart (if needed)
docker compose down
docker compose up -d
```

## 🤖 Step 2: Load Ollama Model (2-3 minutes, REQUIRED)

**IMPORTANT**: This step is **mandatory** before you can chat. The chatbot cannot generate responses without the LLM model.

### 2.1 Run Setup Script

```bash
# Download and load qwen2.5:1.5b model (~1GB download)
docker compose exec api bash /app/scripts/setup_ollama.sh
```

**Expected Output**:
```
🔍 Checking Ollama availability...
✓ Ollama is ready!

📥 Pulling model qwen2.5:1.5b...
pulling manifest
pulling 8b1e21f5fc85... 100% ▕██████████████████▏ 975 MB
✓ Model pulled successfully!

🧪 Testing model generation...
Hello! How can I help you today?
✓ Model generation test successful!

✅ Ollama setup complete!
```

**What this does**:
1. Checks if Ollama service is accessible
2. Downloads qwen2.5:1.5b model (1.5 billion parameters, ~975MB)
3. Loads model into memory
4. Tests generation to ensure it works

**Troubleshooting**:

```bash
# If setup fails, check Ollama service:
docker compose logs ollama

# Manually check Ollama:
docker compose exec ollama ollama list
# Should show: qwen2.5:1.5b

# Manual model pull (if needed):
docker compose exec ollama ollama pull qwen2.5:1.5b

# Test model manually:
docker compose exec ollama ollama run qwen2.5:1.5b "Hello"
```

## ✅ Step 3: Verify Installation (30 seconds)

### 3.1 Health Check

```bash
# Check all services are healthy
curl http://localhost:8000/health
```

**Expected Response**:
```json
{
  "status": "ok",
  "db": true,
  "redis": true,
  "ollama": true
}
```

**All fields must be `true`**. If any are `false`:

- **db: false** → PostgreSQL not ready
  ```bash
  docker compose logs postgres
  docker compose restart postgres
  ```

- **redis: false** → Redis not ready
  ```bash
  docker compose logs redis
  docker compose restart redis
  ```

- **ollama: false** → Ollama not loaded (most common)
  ```bash
  # Wait 1-2 minutes, then retry
  # Or re-run setup script:
  docker compose exec api bash /app/scripts/setup_ollama.sh
  ```

### 3.2 Access Points

Once health check passes, verify these URLs are accessible:

- **Frontend (Web UI)**: http://localhost:3000
  - Should show login/register page
  
- **API Docs (Swagger)**: http://localhost:8000/docs
  - Interactive API documentation
  
- **Health Endpoint**: http://localhost:8000/health
  - Service status check

## 💬 Step 4: Create Account & Start Chatting (2-3 minutes)

### 4.1 Web UI Method (Recommended for First-Time Users)

#### A. Register New Account

1. **Open Browser**: Navigate to http://localhost:3000
2. **Click Register**: Bottom of the login form
3. **Enter Details**:
   - **Email**: `yourname@example.com` (any valid email format)
   - **Password**: Must contain:
     - ✓ At least 8 characters
     - ✓ At least 1 uppercase letter
     - ✓ At least 1 digit
     - ✓ At least 1 special character (!@#$%^&*...)
   - **Example**: `Test123!pass` or `MyPass2024!`
4. **Click Register**: You'll be automatically logged in

#### B. Create Your First Conversation

1. **Click "+ New Conversation"** button (top right)
2. **Optional**: Edit conversation title by clicking on "Untitled Conversation"
3. **You'll see**: Empty chat interface with input box at bottom

#### C. Send Messages with Streaming (NEW!)

1. **Type a message**: e.g., "Hello! Tell me about yourself"
2. **Notice the ⚡ lightning icon**: This is the streaming toggle
   - **⚡ Highlighted (default)**: Streaming enabled - text appears in real-time
   - **⚡ Outline**: Streaming disabled - wait for complete response
3. **Click Send** or press Enter
4. **Watch the magic**:
   - **With streaming (⚡ enabled)**:
     - ~300-500ms: First words appear
     - Text flows in real-time as AI generates
     - Animated bot icon with "Streaming..." badge
     - Response completes in 2-5 seconds total
   - **Without streaming (⚡ disabled)**:
     - Status shows "processing"
     - Wait 2-5 seconds
     - Complete response appears at once

#### D. Try These Sample Messages

**General Conversation**:
- "Hello! How are you?"
- "Tell me a joke"
- "What can you help me with?"

**With FAQ Context** (if FAQ data loaded in Step 6):
- "What is anxiety?"
- "How can I find a therapist?"
- "What are some stress management techniques?"

**Multi-turn Conversation**:
1. "What is machine learning?"
2. "Can you give me an example?"
3. "How is it different from traditional programming?"

### 4.2 API Method (For Developers/Testing)

#### A. Register & Get Token

```bash
# Register new user
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email":"developer@example.com",
    "password":"Dev123!test"
  }'

# Response includes access_token:
# {
#   "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
#   "token_type": "bearer",
#   "user": {
#     "id": "uuid-here",
#     "email": "developer@example.com",
#     "role": "user"
#   }
# }

# Save token to environment variable
export TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."

# Or use jq to extract automatically:
export TOKEN=$(curl -s -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"dev2@example.com","password":"Dev123!test"}' | jq -r '.access_token')
```

#### B. Create Conversation

```bash
# Create conversation
curl -X POST http://localhost:8000/conversations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "API Test Chat"
  }'

# Response:
# {
#   "id": "conversation-uuid",
#   "title": "API Test Chat",
#   "created_at": "2026-02-23T...",
#   "owner_user_id": "user-uuid"
# }

# Save conversation ID
export CONV_ID="conversation-uuid-from-response"

# Or extract with jq:
export CONV_ID=$(curl -s -X POST http://localhost:8000/conversations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"API Test"}' | jq -r '.id')

echo "Conversation ID: $CONV_ID"
```

#### C. Send Message with Streaming (Recommended)

```bash
# Send message and stream response in real-time
curl -N http://localhost:8000/conversations/$CONV_ID/messages/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Tell me a short joke about programming"
  }'

# You'll see Server-Sent Events (SSE) streaming in real-time:
# data: {"type":"message_id","message_id":"msg-uuid-here"}
#
# data: {"type":"content","content":"Why"}
#
# data: {"type":"content","content":" do"}
#
# data: {"type":"content","content":" programmers"}
#
# data: {"type":"content","content":" prefer"}
# ...
# data: {"type":"done","latency_ms":2341}
```

**Streaming Events Explained**:
- `message_id`: UUID of the assistant message (sent first)
- `content`: Text chunks as they're generated (sent multiple times)
- `done`: Streaming complete, includes total latency in milliseconds
- `error`: If something went wrong

#### D. Send Message without Streaming (Regular Mode)

```bash
# Regular mode - queues message for Celery worker
curl -X POST http://localhost:8000/conversations/$CONV_ID/messages \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello, how are you?"
  }'

# Response (immediate):
# {
#   "id": "msg-uuid",
#   "conversation_id": "conv-uuid",
#   "role": "assistant",
#   "content": "",
#   "status": "queued",  ← Message queued for worker
#   "created_at": "2026-02-23T..."
# }

# Poll for completion (check every 1-2 seconds):
export MSG_ID="msg-uuid-from-response"

while true; do
  STATUS=$(curl -s http://localhost:8000/messages/$MSG_ID \
    -H "Authorization: Bearer $TOKEN" | jq -r '.status')
  
  echo "Status: $STATUS"
  
  if [ "$STATUS" = "done" ]; then
    echo "Response ready!"
    curl -s http://localhost:8000/messages/$MSG_ID \
      -H "Authorization: Bearer $TOKEN" | jq -r '.content'
    break
  fi
  
  sleep 1
done
```

#### E. Get Conversation Messages

```bash
# Get all messages in conversation
curl http://localhost:8000/conversations/$CONV_ID \
  -H "Authorization: Bearer $TOKEN" | jq

# Response shows full conversation with all messages:
# {
#   "id": "conv-uuid",
#   "title": "API Test Chat",
#   "created_at": "...",
#   "messages": [
#     {
#       "id": "msg1-uuid",
#       "role": "user",
#       "content": "Hello, how are you?",
#       "status": "done",
#       "created_at": "..."
#     },
#     {
#       "id": "msg2-uuid",
#       "role": "assistant",
#       "content": "I'm doing well, thank you!...",
#       "status": "done",
#       "latency_ms": 2341,
#       "created_at": "..."
#     }
#   ]
# }
```

## 🧪 Step 5: Run Tests (Optional, 2 minutes)

```bash
# Запустить все тесты
docker compose exec api bash /app/scripts/run_tests.sh

# Ожидаемый результат:
# ====== 51 passed in X.XXs ======

# Или запустить pytest напрямую
docker compose exec api pytest tests/ -v

# Для конкретной категории тестов:
docker compose exec api pytest tests/test_auth.py -v
docker compose exec api pytest tests/test_ollama_provider.py -v
```

## Шаг 6: Проверка FAQ (RAG-lite) (2 минуты)

```bash
# 1. Создать admin пользователя
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"admin123","role":"admin"}'

# Сохраните admin access_token

# 2. Создать FAQ
curl -X POST http://localhost:8000/admin/faq \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "title":"Business Hours",
    "content":"We are open Monday-Friday, 9 AM to 5 PM EST.",
    "tags":"hours, schedule"
  }'

# 3. Отправить вопрос, связанный с FAQ
# Создайте диалог и отправьте: "What are your business hours?"
# Бот должен использовать FAQ в ответе
```

## Шаг 7: Проверка кэша (1 минута)

```bash
# Посмотреть логи воркера для cache hit/miss
docker compose logs worker | grep cache

# Ожидаемые события:
# cache_miss - первый запрос к диалогу
# cache_hit - последующие запросы (в течение 120s)
# cache_invalidated - после нового сообщения
```

## Шаг 8: Просмотр документации

### API документация (Swagger)
Откройте http://localhost:8000/docs

### Документация проекта
- `README.md` - Основная документация
- `docs/api.md` - Детальное описание API
- `docs/decisions.md` - Архитектурные решения
- `docs/SPRINT4_SUMMARY.md` - Сводка последнего спринта
- `PROJECT_SUMMARY.md` - Краткая сводка проекта
- `CHECKLIST.md` - Чеклист приёмки

## Проверка функциональности

### Чеклист для проверяющего

- [ ] Все сервисы запустились (`docker compose ps`)
- [ ] Health check возвращает `ok` (`curl http://localhost:8000/health`)
- [ ] Модель Ollama загружена (`setup_ollama.sh`)
- [ ] Frontend открывается (http://localhost:3000)
- [ ] Можно зарегистрироваться
- [ ] Можно создать диалог
- [ ] Можно отправить сообщение
- [ ] Статусы отображаются (queued → processing → done)
- [ ] Ответ от бота приходит (2-5 секунд)
- [ ] Тесты проходят (51 passed)
- [ ] FAQ можно создать (admin)
- [ ] Кэш работает (логи показывают hit/miss)
- [ ] Документация полная и понятная

## Troubleshooting

### Ollama не отвечает
```bash
# Проверить статус
docker compose ps ollama

# Перезапустить
docker compose restart ollama

# Подождать 30 секунд и проверить
curl http://localhost:11434/api/tags
```

### Worker не обрабатывает задачи
```bash
# Проверить логи
docker compose logs worker

# Проверить подключение к Redis
docker compose exec worker redis-cli -h redis ping
# Должно вернуть: PONG

# Перезапустить worker
docker compose restart worker
```

### Тесты не проходят
```bash
# Проверить, что PostgreSQL запущен
docker compose ps postgres

# Проверить логи тестов
docker compose exec api pytest tests/ -v -s

# Запустить конкретный тест
docker compose exec api pytest tests/test_auth.py::test_login_success -v -s
```

### Frontend не открывается
```bash
# Проверить логи
docker compose logs frontend

# Перезапустить
docker compose restart frontend

# Подождать 30 секунд
```

## Остановка проекта

```bash
# Остановить все сервисы
docker compose down

# Остановить и удалить volumes (БД, модели)
docker compose down -v
```

## Полезные команды

```bash
# Логи всех сервисов
docker compose logs -f

# Логи конкретного сервиса
docker compose logs -f api
docker compose logs -f worker
docker compose logs -f ollama

# Войти в контейнер
docker compose exec api bash
docker compose exec worker bash

# Проверить использование ресурсов
docker stats

# Перезапустить конкретный сервис
docker compose restart api
```

## Ожидаемое время выполнения

- Шаг 1 (Запуск): 5 минут
- Шаг 2 (Ollama): 3-5 минут
- Шаг 3 (Health): 1 минута
- Шаг 4 (Использование): 2 минуты
- Шаг 5 (Тесты): 2 минуты
- Шаг 6 (FAQ): 2 минуты
- Шаг 7 (Кэш): 1 минута

**Итого: ~15-20 минут для полной проверки**

## Контакты

Если возникли вопросы или проблемы:
1. Проверьте раздел Troubleshooting выше
2. Посмотрите логи: `docker compose logs <service>`
3. Проверьте README.md для детальных инструкций
4. Проверьте docs/ для технической документации

## Заключение

После выполнения всех шагов вы должны увидеть:
- ✅ Работающее веб-приложение
- ✅ Генерацию ответов через Ollama
- ✅ Все тесты проходят
- ✅ FAQ интеграция работает
- ✅ Кэш функционирует

**Проект готов к использованию!** 🎉
