"""Test script to verify FAQ integration is working."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from core.config import settings
from db.models import FAQItem
from services.faq_service import FAQService


async def test_faq_integration():
    """Test FAQ search and formatting."""
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    print("=" * 70)
    print("FAQ INTEGRATION TEST")
    print("=" * 70)
    
    async with async_session() as session:
        # 1. Check total FAQ count
        result = await session.execute(select(func.count(FAQItem.id)))
        count = result.scalar()
        print(f"\n✅ Total FAQ items in database: {count}")
        
        if count == 0:
            print("\n❌ No FAQ items found!")
            print("Run: docker compose exec api bash /app/scripts/load_mental_health_faq.sh")
            await engine.dispose()
            return
        
        # 2. Show sample FAQ items
        print("\n📋 Sample FAQ items:")
        result = await session.execute(select(FAQItem).limit(3))
        items = result.scalars().all()
        for i, item in enumerate(items, 1):
            print(f"  {i}. {item.title[:70]}...")
            print(f"     Tags: {item.tags}")
        
        # 3. Test search queries
        test_queries = [
            "What does it mean to have a mental illness?",
            "How can I find a therapist?",
            "What causes depression?",
            "treatment options for anxiety",
            "random unrelated query about pizza"
        ]
        
        print("\n🔍 Testing FAQ search:")
        print("-" * 70)
        
        for query in test_queries:
            results = await FAQService.search_relevant(session, query, limit=3)
            print(f"\nQuery: '{query}'")
            print(f"Results: {len(results)} FAQ items found")
            
            if results:
                for i, item in enumerate(results, 1):
                    print(f"  {i}. {item.title[:70]}")
            else:
                print("  (No matching FAQs)")
        
        # 4. Test context formatting
        print("\n📝 Testing context formatting:")
        print("-" * 70)
        
        test_query = "What does mental illness mean?"
        results = await FAQService.search_relevant(session, test_query, limit=2)
        context = FAQService.format_context(results)
        
        if context:
            print(f"\nFormatted context ({len(context)} chars):")
            print("```")
            print(context[:500] + "..." if len(context) > 500 else context)
            print("```")
        else:
            print("(No context generated)")
        
        print("\n" + "=" * 70)
        print("✅ FAQ INTEGRATION TEST COMPLETE")
        print("=" * 70)
        print("\nTo see FAQ in action:")
        print("1. Start a conversation: http://localhost:3000")
        print("2. Ask: 'What does it mean to have a mental illness?'")
        print("3. Watch logs: docker compose logs -f worker | grep FAQ")
    
    await engine.dispose()


if __name__ == '__main__':
    asyncio.run(test_faq_integration())
