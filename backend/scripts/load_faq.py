"""Script to load FAQ data from CSV into the database."""

import asyncio
import csv
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from core.config import settings
from db.models import FAQItem


async def load_faq_from_csv(csv_path: str) -> None:
    """Load FAQ items from CSV file into database.
    
    Args:
        csv_path: Path to the CSV file
    """
    # Create database engine and session
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    # Read CSV file
    faq_items = []
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Map CSV columns to FAQ model fields
            # Questions -> title, Answers -> content
            title = row.get('Questions', '').strip()
            content = row.get('Answers', '').strip()
            
            if title and content:
                # Extract potential tags from the question
                # (simple approach: take key words)
                tags = extract_tags(title)
                
                faq_items.append({
                    'title': title,
                    'content': content,
                    'tags': tags
                })

    print(f"Found {len(faq_items)} FAQ items in CSV")

    # Insert into database
    async with async_session() as session:
        # Check if FAQ items already exist to avoid duplicates
        stmt = select(FAQItem)
        result = await session.execute(stmt)
        existing_count = len(result.scalars().all())
        
        if existing_count > 0:
            response = input(f"Database already has {existing_count} FAQ items. "
                           f"Delete and reload? (yes/no): ")
            if response.lower() == 'yes':
                # Delete existing FAQ items
                for item in result.scalars().all():
                    await session.delete(item)
                await session.commit()
                print(f"Deleted {existing_count} existing FAQ items")
            else:
                print("Skipping load. Exiting.")
                return

        # Insert new FAQ items
        for item_data in faq_items:
            faq_item = FAQItem(**item_data)
            session.add(faq_item)
        
        await session.commit()
        print(f"Successfully loaded {len(faq_items)} FAQ items into database")

    await engine.dispose()


def extract_tags(question: str) -> str:
    """Extract simple tags from question text.
    
    Args:
        question: Question text
        
    Returns:
        Comma-separated tags
    """
    # Simple tag extraction: common mental health keywords
    keywords = [
        'mental health', 'mental illness', 'depression', 'anxiety',
        'medication', 'therapy', 'treatment', 'support', 'symptoms',
        'counsellor', 'psychologist', 'psychiatrist', 'doctor',
        'self-help', 'grief', 'substance', 'crisis', 'wellness'
    ]
    
    question_lower = question.lower()
    found_tags = [keyword for keyword in keywords if keyword in question_lower]
    
    return ', '.join(found_tags) if found_tags else 'general'


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python load_faq.py <path_to_csv>")
        print("Example: python load_faq.py /path/to/Mental_Health_FAQ.csv")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    
    if not Path(csv_path).exists():
        print(f"Error: File not found: {csv_path}")
        sys.exit(1)
    
    asyncio.run(load_faq_from_csv(csv_path))
