# API Documentation

Base URL: `http://localhost:8000/api`

All endpoints (except auth) require JWT authentication via `Authorization: Bearer <token>` header.

## Authentication

### Register User

```http
POST /auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "role": "user"  // optional, defaults to "user"
}
```

**Response (201 Created):**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

**Errors:**
- `409 Conflict` - Email already registered
- `422 Unprocessable Entity` - Invalid input

---

### Login

```http
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "SecurePass123!"
}
```

**Response (200 OK):**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

**Errors:**
- `401 Unauthorized` - Invalid credentials

---

### Refresh Token

```http
POST /auth/refresh
Content-Type: application/json

{
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

**Response (200 OK):**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

**Errors:**
- `401 Unauthorized` - Invalid or expired refresh token

---

## Conversations

### Create Conversation

```http
POST /conversations
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "My Chat"  // optional
}
```

**Response (201 Created):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "owner_user_id": "123e4567-e89b-12d3-a456-426614174000",
  "title": "My Chat",
  "created_at": "2024-01-15T10:30:00Z"
}
```

---

### List Conversations

```http
GET /conversations?page=1&limit=20
Authorization: Bearer <token>
```

**Query Parameters:**
- `page` (optional, default: 1) - Page number
- `limit` (optional, default: 20) - Items per page

**Response (200 OK):**
```json
{
  "items": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "owner_user_id": "123e4567-e89b-12d3-a456-426614174000",
      "title": "My Chat",
      "created_at": "2024-01-15T10:30:00Z"
    }
  ],
  "total": 42,
  "page": 1,
  "limit": 20
}
```

---

### Get Conversation Details

```http
GET /conversations/{conversation_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "owner_user_id": "123e4567-e89b-12d3-a456-426614174000",
  "title": "My Chat",
  "created_at": "2024-01-15T10:30:00Z",
  "messages": [
    {
      "id": "660e8400-e29b-41d4-a716-446655440001",
      "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
      "role": "user",
      "content": "Hello!",
      "status": "done",
      "provider": null,
      "latency_ms": null,
      "error": null,
      "created_at": "2024-01-15T10:31:00Z"
    },
    {
      "id": "660e8400-e29b-41d4-a716-446655440002",
      "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
      "role": "assistant",
      "content": "Hi! How can I help you?",
      "status": "done",
      "provider": "ollama",
      "latency_ms": 2345,
      "error": null,
      "created_at": "2024-01-15T10:31:05Z"
    }
  ]
}
```

**Errors:**
- `404 Not Found` - Conversation not found or access denied

---

### Delete Conversation

```http
DELETE /conversations/{conversation_id}
Authorization: Bearer <token>
```

**Response (204 No Content)**

**Errors:**
- `404 Not Found` - Conversation not found or access denied

---

## Messages

### Send Message

```http
POST /conversations/{conversation_id}/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "text": "What is the weather like?",
  "temperature": 0.7  // optional, default: 0.7
}
```

**Response (201 Created):**
```json
{
  "message_id": "770e8400-e29b-41d4-a716-446655440003",
  "status": "queued"
}
```

**Errors:**
- `404 Not Found` - Conversation not found
- `422 Unprocessable Entity` - Invalid input (empty text, too long, etc.)

---

### Get Message Status

```http
GET /messages/{message_id}
Authorization: Bearer <token>
```

**Response (200 OK):**

**Queued:**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440003",
  "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
  "role": "assistant",
  "content": "",
  "status": "queued",
  "provider": "ollama",
  "latency_ms": null,
  "error": null,
  "created_at": "2024-01-15T10:32:00Z"
}
```

**Processing:**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440003",
  "status": "processing",
  "content": "",
  ...
}
```

**Done:**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440003",
  "status": "done",
  "content": "The weather is sunny with a temperature of 22°C.",
  "provider": "ollama",
  "latency_ms": 2345,
  "error": null,
  ...
}
```

**Failed:**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440003",
  "status": "failed",
  "content": "",
  "error": "Ollama generation failed after 3 attempts: Timeout after 60s",
  ...
}
```

**Errors:**
- `404 Not Found` - Message not found

---

## FAQ (Admin Only)

### Create FAQ

```http
POST /admin/faq
Authorization: Bearer <admin_token>
Content-Type: application/json

{
  "title": "Business Hours",
  "content": "We are open Monday-Friday, 9 AM to 5 PM EST.",
  "tags": "hours, schedule, support"  // optional
}
```

**Response (201 Created):**
```json
{
  "id": "880e8400-e29b-41d4-a716-446655440004",
  "title": "Business Hours",
  "content": "We are open Monday-Friday, 9 AM to 5 PM EST.",
  "tags": "hours, schedule, support",
  "created_at": "2024-01-15T10:00:00Z",
  "updated_at": "2024-01-15T10:00:00Z"
}
```

**Errors:**
- `403 Forbidden` - User is not admin
- `422 Unprocessable Entity` - Invalid input

---

### List FAQs

```http
GET /admin/faq?page=1&limit=50
Authorization: Bearer <admin_token>
```

**Response (200 OK):**
```json
{
  "items": [
    {
      "id": "880e8400-e29b-41d4-a716-446655440004",
      "title": "Business Hours",
      "content": "We are open Monday-Friday, 9 AM to 5 PM EST.",
      "tags": "hours, schedule, support",
      "created_at": "2024-01-15T10:00:00Z",
      "updated_at": "2024-01-15T10:00:00Z"
    }
  ],
  "total": 15,
  "page": 1,
  "limit": 50
}
```

---

### Get FAQ by ID

```http
GET /admin/faq/{faq_id}
Authorization: Bearer <admin_token>
```

**Response (200 OK):**
```json
{
  "id": "880e8400-e29b-41d4-a716-446655440004",
  "title": "Business Hours",
  "content": "We are open Monday-Friday, 9 AM to 5 PM EST.",
  "tags": "hours, schedule, support",
  "created_at": "2024-01-15T10:00:00Z",
  "updated_at": "2024-01-15T10:00:00Z"
}
```

**Errors:**
- `404 Not Found` - FAQ not found

---

### Delete FAQ

```http
DELETE /admin/faq/{faq_id}
Authorization: Bearer <admin_token>
```

**Response (204 No Content)**

**Errors:**
- `404 Not Found` - FAQ not found

---

## Health Check

### System Health

```http
GET /health
```

**Response (200 OK):**
```json
{
  "status": "ok",
  "db": true,
  "redis": true,
  "ollama": true
}
```

**Degraded:**
```json
{
  "status": "degraded",
  "db": true,
  "redis": false,
  "ollama": true
}
```

---

## Error Responses

All error responses follow this format:

```json
{
  "detail": "Error message describing what went wrong"
}
```

### Common HTTP Status Codes

- `200 OK` - Request successful
- `201 Created` - Resource created successfully
- `204 No Content` - Request successful, no content to return
- `400 Bad Request` - Invalid request format
- `401 Unauthorized` - Missing or invalid authentication
- `403 Forbidden` - Insufficient permissions
- `404 Not Found` - Resource not found
- `409 Conflict` - Resource already exists
- `422 Unprocessable Entity` - Validation error
- `500 Internal Server Error` - Server error

---

## Rate Limiting

Currently not implemented. For production, consider adding rate limiting per user/IP.

---

## Pagination

List endpoints support pagination via query parameters:

- `page` - Page number (1-indexed)
- `limit` - Items per page

Response includes:
- `items` - Array of items
- `total` - Total count of items
- `page` - Current page
- `limit` - Items per page

---

## Message Status Flow

```
user sends message
    ↓
user message: status = "done" (immediate)
    ↓
assistant message: status = "queued"
    ↓
worker picks up task
    ↓
status = "processing"
    ↓
LLM generates response
    ↓
status = "done" (success)
  OR
status = "failed" (error)
```

---

## Authentication Flow

```
1. Register or Login
   → Receive access_token (30 min) + refresh_token (7 days)

2. Use access_token for API requests
   → Include in Authorization header

3. When access_token expires
   → Use refresh_token to get new access_token

4. When refresh_token expires
   → User must login again
```

---

## FAQ Integration (RAG-lite)

When a user sends a message:

1. Worker searches FAQ database for relevant items
2. Top 5 matching FAQs are retrieved (ILIKE search on title/content/tags)
3. FAQ content is added to LLM prompt as context
4. LLM generates response using FAQ knowledge
5. FAQ IDs used are logged for analytics

This allows the bot to answer questions using company-specific knowledge without retraining the model.
