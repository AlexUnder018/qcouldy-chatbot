# Loading Mental Health FAQ Data

This guide explains how to load the Mental Health FAQ CSV data into your chatbot system.

## Quick Start

### Option 1: Copy CSV to Container (Recommended)

```bash
# 1. Copy the CSV file to the api container
docker cp ~/Downloads/Mental_Health_FAQ.csv chatbot-api-1:/app/Mental_Health_FAQ.csv

# 2. Run the loading script
docker compose exec api bash /app/scripts/load_mental_health_faq.sh

# 3. Verify the data was loaded
docker compose exec api python -c "
import asyncio
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import sessionmaker
from core.config import settings
from db.models import FAQItem

async def count_faq():
    engine = create_async_engine(settings.DATABASE_URL)
    async with engine.begin() as conn:
        from sqlalchemy.ext.asyncio import AsyncSession
        session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with session() as s:
            result = await s.execute(select(func.count(FAQItem.id)))
            count = result.scalar()
            print(f'✅ Total FAQ items in database: {count}')
    await engine.dispose()

asyncio.run(count_faq())
"
```

### Option 2: Volume Mount (Persistent Access)

If you want to keep the CSV accessible for future reloads, add a volume mount:

1. Edit your `docker-compose.yml` and add to the `api` service:

```yaml
services:
  api:
    volumes:
      - ./backend:/app
      - ./backend/alembic:/app/alembic
      - ./Mental_Health_FAQ.csv:/app/data/Mental_Health_FAQ.csv  # Add this line
```

2. Copy CSV to project root and restart:

```bash
# Copy CSV to project directory
cp ~/Downloads/Mental_Health_FAQ.csv /Users/alikhantoleberdyev/PycharmProjects/chatbot/

# Restart services to pick up volume mount
docker compose down
docker compose up -d

# Load the FAQ data
docker compose exec api bash /app/scripts/load_mental_health_faq.sh /app/data/Mental_Health_FAQ.csv
```

## How It Works

### 1. CSV Format

The script expects a CSV with these columns:
- `Question_ID` - Ignored (we use auto-generated UUIDs)
- `Questions` - Mapped to FAQ `title` field
- `Answers` - Mapped to FAQ `content` field

### 2. Tag Extraction

The script automatically extracts tags from questions by matching common mental health keywords:
- mental health, mental illness, depression, anxiety
- medication, therapy, treatment, support, symptoms
- counsellor, psychologist, psychiatrist, doctor
- self-help, grief, substance, crisis, wellness

### 3. Duplicate Handling

If FAQ items already exist in the database, the script will prompt you to either:
- Delete existing items and reload (answer `yes`)
- Keep existing items and exit (answer `no`)

## Testing the FAQ System

### Test via API

```bash
# 1. Register/login and get access token
TOKEN=$(curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"testpass123"}' \
  | jq -r '.access_token')

# 2. Create a conversation
CONV_ID=$(curl -X POST http://localhost:8000/api/conversations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Mental Health Questions"}' \
  | jq -r '.id')

# 3. Ask a question related to mental health
curl -X POST http://localhost:8000/api/conversations/$CONV_ID/messages \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"What does it mean to have a mental illness?"}'

# 4. Wait a few seconds and check the response
# The bot should include information from the FAQ in its answer
```

### Test via Frontend

1. Open http://localhost:3000
2. Login with your credentials
3. Create a new chat
4. Ask mental health questions like:
   - "What does it mean to have a mental illness?"
   - "Who does mental illness affect?"
   - "What causes mental health problems?"
   - "What treatment options are available?"
   - "How can I find a therapist?"

The bot will search the FAQ database and include relevant information in its responses.

### Check Logs for FAQ Usage

```bash
# Watch worker logs to see FAQ search in action
docker compose logs -f worker | grep -i faq

# You should see log entries showing:
# - FAQ search queries
# - Number of FAQ items found
# - FAQ context being added to the prompt
```

## How the RAG System Works

The FAQ system follows this flow:

1. **User sends a message** → Stored in database with status `queued`

2. **Celery worker picks up task**:
   - Searches FAQ database using the user's message
   - Uses ILIKE pattern matching on title and content
   - Returns top 3 most relevant FAQ items

3. **Build LLM prompt**:
   ```
   System: You are a helpful assistant...
   
   [If FAQ items found:]
   Here is relevant information from our knowledge base:
   1. [FAQ title]
      [FAQ content]
   
   [Conversation history...]
   
   User: [Current message]
   ```

4. **Ollama generates response** using the enriched context

5. **Response returned** with FAQ knowledge integrated

## Improving the FAQ Search

The current implementation uses simple ILIKE pattern matching. For better results, you can:

### Option A: Add Full-Text Search

```python
# In backend/db/models.py, add to FAQItem:
from sqlalchemy import Index
from sqlalchemy.dialects.postgresql import TSVECTOR

class FAQItem(Base):
    # ... existing fields ...
    
    search_vector: Mapped[str] = mapped_column(TSVECTOR, nullable=True)

# Add index
__table_args__ = (
    Index('idx_faq_search', 'search_vector', postgresql_using='gin'),
)
```

### Option B: Use Embeddings (True RAG)

For semantic search using embeddings:

1. Install sentence-transformers: `pip install sentence-transformers`
2. Add vector column: `embedding: Mapped[list[float]]`
3. Use pgvector extension in PostgreSQL
4. Update FAQ service to use cosine similarity

## Troubleshooting

### CSV not found
```bash
# Check the file location
docker compose exec api ls -la /app/ | grep Mental

# If missing, copy again
docker cp ~/Downloads/Mental_Health_FAQ.csv chatbot-api-1:/app/Mental_Health_FAQ.csv
```

### Database connection error
```bash
# Check database is running
docker compose ps postgres

# Check database logs
docker compose logs postgres

# Restart if needed
docker compose restart postgres api
```

### FAQ not being used in responses
```bash
# Verify FAQ items exist
docker compose exec api python -c "
import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import sessionmaker
from core.config import settings
from db.models import FAQItem

async def check_faq():
    engine = create_async_engine(settings.DATABASE_URL)
    session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session() as s:
        from sqlalchemy.ext.asyncio import AsyncSession
        result = await s.execute(select(FAQItem).limit(5))
        items = result.scalars().all()
        for item in items:
            print(f'Title: {item.title[:80]}...')
    await engine.dispose()

asyncio.run(check_faq())
"

# Check worker logs for FAQ search
docker compose logs worker | tail -50
```

## Manual Database Access

If you need to query or modify FAQ items directly:

```bash
# Access PostgreSQL
docker compose exec postgres psql -U chatbot_user -d chatbot

# View FAQ items
SELECT id, title, tags FROM faq_items LIMIT 5;

# Count total FAQ items
SELECT COUNT(*) FROM faq_items;

# Search for specific topics
SELECT title FROM faq_items WHERE content ILIKE '%depression%' LIMIT 5;

# Delete all FAQ items (if you want to reload)
DELETE FROM faq_items;
```

## Next Steps

After loading FAQ data, you can:

1. **Monitor usage**: Check logs to see which FAQ items are being retrieved
2. **Add more FAQs**: Use the admin API endpoints to add custom FAQs
3. **Improve search**: Implement full-text search or embeddings for better matching
4. **Update content**: FAQ items have an `updated_at` timestamp for version tracking

## Admin API for FAQ Management

If you need to add/edit FAQ items manually:

```bash
# Create admin user
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"admin123","role":"admin"}'

# Login as admin
ADMIN_TOKEN=$(curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"admin123"}' \
  | jq -r '.access_token')

# List all FAQs
curl http://localhost:8000/admin/faq \
  -H "Authorization: Bearer $ADMIN_TOKEN"

# Add a new FAQ
curl -X POST http://localhost:8000/admin/faq \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Custom Question",
    "content": "Custom Answer",
    "tags": "custom, example"
  }'
```
