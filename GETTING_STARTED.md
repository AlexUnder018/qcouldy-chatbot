# Быстрый старт для проверяющего

Этот файл содержит пошаговые инструкции для быстрого запуска и проверки проекта.

## Предварительные требования

- Docker и Docker Compose установлены
- Свободны порты: 3000, 8000, 5432, 6379, 11434
- Минимум 4GB RAM для Ollama
- Интернет для загрузки Docker образов и модели

## Шаг 1: Запуск всех сервисов (5 минут)

```bash
# Клонировать репозиторий (если ещё не сделано)
cd chatbot

# Запустить все сервисы
docker compose up --build -d

# Проверить, что все сервисы запущены
docker compose ps

# Должно быть 6 сервисов в состоянии "Up":
# - chatbot-frontend-1
# - chatbot-api-1
# - chatbot-worker-1
# - chatbot-postgres-1
# - chatbot-redis-1
# - chatbot-ollama-1
```

## Шаг 2: Загрузка модели Ollama (3-5 минут)

```bash
# Загрузить и проверить модель
docker compose exec api bash /app/scripts/setup_ollama.sh

# Ожидаемый вывод:
# ✓ Ollama is ready!
# ✓ Model pulled successfully!
# ✓ Model qwen2.5:1.5b is available!
# ✓ Model generation test successful!
```

## Шаг 3: Проверка работоспособности (1 минута)

```bash
# Проверить health check
curl http://localhost:8000/health

# Ожидаемый ответ:
# {"status":"ok","db":true,"redis":true,"ollama":true}

# Если ollama:false, подождите 1-2 минуты и повторите
```

## Шаг 4: Использование приложения (2 минуты)

### Через браузер

1. Откройте http://localhost:3000
2. Нажмите "Register" или используйте тестовые данные:
   - Email: `test@example.com`
   - Password: `testpass123`
3. Создайте новый диалог (кнопка "New Chat")
4. Отправьте сообщение, например: "Hello, how are you?"
5. Наблюдайте статусы:
   - `queued` - сообщение в очереди
   - `processing` - генерация идёт
   - `done` - ответ готов (через 2-5 секунд)

### Через API (альтернатива)

```bash
# 1. Регистрация
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@example.com","password":"demo123"}'

# Сохраните access_token из ответа

# 2. Создать диалог
curl -X POST http://localhost:8000/api/conversations \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Test Chat"}'

# Сохраните conversation_id из ответа

# 3. Отправить сообщение
curl -X POST http://localhost:8000/api/conversations/<conversation_id>/messages \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"text":"Hello!"}'

# Сохраните message_id из ответа

# 4. Проверить статус (повторять каждую секунду)
curl http://localhost:8000/api/messages/<message_id> \
  -H "Authorization: Bearer <access_token>"

# Когда status="done", вы увидите ответ в поле content
```

## Шаг 5: Запуск тестов (2 минуты)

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
