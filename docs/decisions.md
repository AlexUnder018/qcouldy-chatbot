# Архитектурные решения

Этот документ объясняет ключевые архитектурные решения, принятые при разработке AI ChatBot.

## 1. Асинхронная обработка через очередь (Celery + Redis)

### Решение
Генерация ответов LLM происходит в фоновом воркере через Celery, а не в HTTP-запросе.

### Почему?

**Проблема синхронной обработки:**
- LLM генерация занимает 2-10+ секунд
- HTTP timeout может прервать запрос
- Блокирует API worker на время генерации
- Плохой UX - пользователь ждёт без обратной связи

**Преимущества асинхронной обработки:**
- ✅ API отвечает мгновенно (< 100ms)
- ✅ Пользователь видит статус в реальном времени
- ✅ Можно обрабатывать много запросов параллельно
- ✅ Retry и error handling в воркере
- ✅ Масштабируемость - можно добавить больше воркеров

**Альтернативы:**
- Server-Sent Events (SSE) - сложнее реализация, требует держать соединение
- WebSocket - избыточно для нашего случая
- Синхронный HTTP - неприемлемо из-за таймаутов

### Реализация

```python
# API endpoint
@router.post("/conversations/{id}/messages")
async def send_message(conversation_id, text):
    # 1. Сохранить user message
    user_msg = await create_user_message(conversation_id, text)
    
    # 2. Создать assistant message (queued)
    assistant_msg = await create_assistant_message(conversation_id)
    
    # 3. Отправить в очередь
    generate_reply.delay(str(assistant_msg.id))
    
    # 4. Вернуть немедленно
    return {"message_id": assistant_msg.id, "status": "queued"}

# Worker
@celery_app.task
def generate_reply(message_id):
    # Обработка в фоне
    ...
```

---

## 2. Redis для кэширования контекста

### Решение
Последние сообщения диалога кэшируются в Redis с TTL 120 секунд.

### Почему?

**Проблема без кэша:**
- Каждая генерация требует запрос к PostgreSQL
- Контекст (20 сообщений) запрашивается для каждого ответа
- Лишняя нагрузка на БД

**Преимущества кэширования:**
- ✅ Снижение latency (10ms vs 50-100ms)
- ✅ Меньше нагрузки на PostgreSQL
- ✅ Лучшая производительность при высокой нагрузке

**Почему TTL 120s?**
- Диалоги обновляются нечасто (раз в несколько секунд)
- 2 минуты - баланс между свежестью и эффективностью
- Кэш инвалидируется после каждого нового сообщения

**Альтернативы:**
- Без кэша - проще, но медленнее
- Memcached - похож на Redis, но Redis уже используется для Celery
- Application-level cache - не работает с несколькими воркерами

### Реализация

```python
# Попытка получить из кэша
cached = await cache.get_last_messages(conversation_id)
if cached:
    return cached  # Cache HIT

# Cache MISS - запрос к БД
messages = await db.query(Message).filter(...).all()

# Сохранить в кэш
await cache.set_last_messages(conversation_id, messages, ttl=120)

return messages
```

---

## 3. RAG-lite через простой поиск по FAQ

### Решение
Используем простой ILIKE поиск по PostgreSQL для поиска релевантных FAQ.

### Почему?

**Требования:**
- Бот должен использовать "знания компании"
- Простая реализация для MVP
- Не требует дополнительных сервисов

**Почему ILIKE, а не vector embeddings?**

**Преимущества ILIKE:**
- ✅ Простая реализация (10 строк SQL)
- ✅ Не требует дополнительных зависимостей
- ✅ Работает "из коробки" с PostgreSQL
- ✅ Достаточно для небольшой базы FAQ (< 1000 items)

**Недостатки ILIKE:**
- ❌ Не понимает семантику (синонимы, перефразирование)
- ❌ Медленно на больших объёмах (> 10k items)
- ❌ Только точное совпадение слов

**Для production:**
- PostgreSQL full-text search (tsvector)
- Vector embeddings (pgvector + sentence-transformers)
- Elasticsearch для больших объёмов

### Реализация

```sql
SELECT * FROM faq_items
WHERE LOWER(title) LIKE '%query%'
   OR LOWER(content) LIKE '%query%'
   OR LOWER(tags) LIKE '%query%'
ORDER BY updated_at DESC
LIMIT 5
```

---

## 4. Retry с exponential backoff

### Решение
При ошибках Ollama делаем 3 попытки с задержками 1s, 2s, 4s.

### Почему?

**Типичные ошибки:**
- Временные сетевые проблемы
- Ollama перегружен
- Timeout из-за большой модели

**Почему exponential backoff?**
- ✅ Даёт время системе восстановиться
- ✅ Не перегружает систему повторными запросами
- ✅ Стандартная практика для retry логики

**Почему 3 попытки?**
- 1 попытка - недостаточно для временных сбоев
- 5+ попыток - слишком долго ждать (1+2+4+8+16 = 31s)
- 3 попытки - баланс (1+2+4 = 7s дополнительно)

### Реализация

```python
for attempt in range(max_retries):
    try:
        return await ollama.generate(messages)
    except Exception as e:
        if attempt < max_retries - 1:
            backoff = 2 ** attempt  # 1, 2, 4 seconds
            await asyncio.sleep(backoff)
        else:
            raise
```

---

## 5. Idempotency в воркере

### Решение
Воркер проверяет статус сообщения перед обработкой. Если уже `done`, пропускает.

### Почему?

**Проблема без idempotency:**
- Celery может повторно отправить задачу (network issues, restart)
- Пользователь может случайно отправить дважды
- Результат - дублирование ответов

**Преимущества idempotency:**
- ✅ Безопасно повторять задачу
- ✅ Нет дублирования ответов
- ✅ Предсказуемое поведение

### Реализация

```python
@celery_app.task
def generate_reply(message_id):
    message = db.get(Message, message_id)
    
    # Idempotency check
    if message.status == "done":
        logger.info("Message already processed, skipping")
        return
    
    # Продолжить обработку
    ...
```

---

## 6. Статусы сообщений

### Решение
Используем 4 статуса: `queued`, `processing`, `done`, `failed`.

### Почему?

**Требования UX:**
- Пользователь должен видеть прогресс
- Понятно, когда ответ готов
- Видно, если что-то пошло не так

**Почему именно эти статусы?**

- `queued` - задача в очереди, ещё не началась
- `processing` - воркер обрабатывает прямо сейчас
- `done` - успешно завершено
- `failed` - ошибка, можно retry

**Альтернативы:**
- Только `pending` и `done` - не видно прогресса
- Больше статусов (`fetching_context`, `calling_llm`, etc.) - избыточно

### Поток статусов

```
queued → processing → done
                   ↘ failed
```

---

## 7. JWT с refresh tokens

### Решение
Access token (30 мин) + Refresh token (7 дней).

### Почему?

**Безопасность:**
- Короткий access token - меньше риск при утечке
- Refresh token позволяет не логиниться каждые 30 минут
- Refresh token можно отозвать (blacklist в Redis)

**Почему 30 минут?**
- Баланс между безопасностью и UX
- Достаточно для активной сессии
- Не слишком часто нужно обновлять

**Почему 7 дней для refresh?**
- Пользователь не должен логиниться каждый день
- Достаточно короткий для безопасности
- Стандартная практика

### Реализация

```python
# Login
access_token = create_access_token(user_id, expires_delta=30min)
refresh_token = create_refresh_token(user_id, expires_delta=7days)

# Refresh
@router.post("/auth/refresh")
def refresh(refresh_token):
    user_id = verify_refresh_token(refresh_token)
    new_access_token = create_access_token(user_id)
    return {"access_token": new_access_token}
```

---

## 8. Структура проекта (слои)

### Решение
Разделение на слои: API → Services → Providers → DB.

### Почему?

**Проблема монолита:**
- Весь код в одном файле
- Сложно тестировать
- Сложно менять (tight coupling)

**Преимущества слоёв:**
- ✅ Separation of concerns
- ✅ Легко тестировать (mock слои)
- ✅ Легко менять реализацию (например, заменить Ollama на другой LLM)
- ✅ Переиспользование кода

### Слои

```
┌─────────────────┐
│   API Layer     │  - HTTP endpoints, validation
│   (api/)        │  - Request/Response handling
└────────┬────────┘
         │
┌────────▼────────┐
│ Service Layer   │  - Business logic
│ (services/)     │  - Orchestration
└────────┬────────┘
         │
┌────────▼────────┐
│ Provider Layer  │  - External integrations
│ (providers/)    │  - Ollama, etc.
└────────┬────────┘
         │
┌────────▼────────┐
│   DB Layer      │  - Models, queries
│   (db/)         │  - Migrations
└─────────────────┘
```

**Пример:**
```python
# API - только HTTP
@router.post("/messages")
async def send_message(data, db, user):
    service = MessageService(db)
    return await service.send_message(conversation_id, text)

# Service - бизнес-логика
class MessageService:
    async def send_message(self, conv_id, text):
        # Создать сообщения
        # Отправить в очередь
        ...

# Provider - интеграция с Ollama
class OllamaProvider:
    async def generate(self, messages):
        # HTTP запрос к Ollama
        ...
```

---

## 9. Docker Compose для всего стека

### Решение
Все сервисы (API, Worker, DB, Redis, Ollama, Frontend) в одном docker-compose.yml.

### Почему?

**Требования:**
- Новый разработчик должен запустить проект одной командой
- Все зависимости должны быть изолированы
- Одинаковое окружение для всех

**Преимущества Docker Compose:**
- ✅ Одна команда: `docker compose up`
- ✅ Все зависимости включены
- ✅ Изоляция от хост-системы
- ✅ Легко воспроизвести окружение

**Альтернативы:**
- Kubernetes - избыточно для локальной разработки
- Отдельная установка сервисов - сложно, разное окружение у разработчиков
- Виртуальные машины - медленнее, больше ресурсов

---

## 10. Ollama локально (без платных API)

### Решение
Используем Ollama для локального inference вместо OpenAI/Anthropic API.

### Почему?

**Требования:**
- Нет платных API
- Работает полностью локально
- Нет зависимости от внешних сервисов

**Преимущества Ollama:**
- ✅ Бесплатно
- ✅ Приватность - данные не уходят наружу
- ✅ Работает offline
- ✅ Простой API (совместим с OpenAI)
- ✅ Много моделей (llama, qwen, deepseek, etc.)

**Недостатки:**
- ❌ Требует GPU для быстрой работы
- ❌ Качество ниже, чем GPT-4
- ❌ Медленнее облачных API

**Для production:**
- Можно легко заменить на OpenAI/Anthropic (тот же интерфейс)
- Или использовать оба (Ollama для простых запросов, API для сложных)

---

## 11. Логирование (structlog)

### Решение
Структурированные JSON логи с контекстом (user_id, conversation_id, message_id).

### Почему?

**Проблема обычных логов:**
- Сложно парсить
- Нет контекста
- Сложно искать по полям

**Преимущества structlog:**
- ✅ JSON формат - легко парсить
- ✅ Контекст в каждом логе
- ✅ Легко фильтровать (по user_id, conversation_id, etc.)
- ✅ Готово для ELK/Grafana

### Пример

```json
{
  "event": "message_generation_success",
  "message_id": "uuid",
  "conversation_id": "uuid",
  "user_id": "uuid",
  "latency_ms": 2345,
  "faq_count": 2,
  "timestamp": "2024-01-15T10:30:00Z"
}
```

---

## 12. Тесты (pytest + mocks)

### Решение
Unit тесты с mock'ами для внешних зависимостей.

### Почему?

**Требования:**
- Тесты должны быть быстрыми
- Не зависеть от внешних сервисов (Ollama)
- Покрывать критичную логику

**Почему mock'и?**
- ✅ Быстро (не ждём реального Ollama)
- ✅ Надёжно (не зависит от доступности Ollama)
- ✅ Контролируемо (можем симулировать ошибки)

**Что тестируем:**
- Auth flow
- CRUD операций
- Message flow (без реального LLM)
- OllamaProvider (с mock HTTP)
- Worker idempotency
- Cache hit/miss

---

## Итоги

Все решения направлены на:
- ✅ Простоту разработки и поддержки
- ✅ Надёжность и отказоустойчивость
- ✅ Хорошую производительность
- ✅ Масштабируемость
- ✅ Безопасность

Для MVP выбраны простые решения (ILIKE search, простой кэш), которые легко улучшить в будущем (vector search, более сложный кэш).
