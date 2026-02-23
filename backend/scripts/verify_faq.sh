#!/bin/bash
# Quick verification script to check FAQ integration

set -e

echo "=================================="
echo "FAQ INTEGRATION VERIFICATION"
echo "=================================="
echo ""

# Step 1: Check FAQ count
echo "📊 Step 1: Checking FAQ database..."
docker compose exec -T api python -c "
import asyncio
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from core.config import settings
from db.models import FAQItem

async def count():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as s:
        result = await s.execute(select(func.count(FAQItem.id)))
        count = result.scalar()
        print(f'Total FAQ items: {count}')
        if count == 0:
            print('ERROR: No FAQ items found. Please load FAQ data first.')
            exit(1)
    await engine.dispose()

asyncio.run(count())
" || {
    echo "❌ No FAQ items found!"
    echo "Run: docker compose exec api bash /app/scripts/load_mental_health_faq.sh"
    exit 1
}

echo ""
echo "✅ FAQ database is populated"
echo ""

# Step 2: Run integration test
echo "🔍 Step 2: Testing FAQ search..."
docker compose exec -T api python /app/scripts/test_faq_integration.py

echo ""
echo "=================================="
echo "✅ VERIFICATION COMPLETE"
echo "=================================="
echo ""
echo "To test in real conversation:"
echo ""
echo "1. Open http://localhost:3000 and create a chat"
echo ""
echo "2. Ask mental health questions like:"
echo "   - 'What does it mean to have a mental illness?'"
echo "   - 'How can I find a therapist?'"
echo "   - 'What are the symptoms of mental health problems?'"
echo ""
echo "3. Watch worker logs in another terminal:"
echo "   docker compose logs -f worker | grep -E 'FAQ|🔍'"
echo ""
echo "You should see lines like:"
echo "   🔍 FAQ SEARCH: Found 3 relevant items for query: '...'"
echo "   ✅ FAQ CONTEXT: Added XXX chars of FAQ context to system prompt"
echo ""
