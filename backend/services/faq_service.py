"""FAQ service for RAG-lite functionality."""

from typing import List
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import FAQItem


class FAQService:
    """Service for FAQ operations and RAG-lite search."""

    @staticmethod
    def _extract_keywords(query: str) -> List[str]:
        """Extract meaningful keywords from query.
        
        Args:
            query: User query text
            
        Returns:
            List of keywords
        """
        # Remove common stop words
        stop_words = {
            'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
            'should', 'may', 'might', 'can', 'i', 'you', 'he', 'she', 'it', 'we',
            'they', 'what', 'when', 'where', 'who', 'which', 'how', 'why', 'to',
            'from', 'in', 'on', 'at', 'by', 'for', 'with', 'about', 'of', 'my'
        }
        
        # Split query into words and filter
        words = query.lower().split()
        keywords = [w.strip('?.,!;:') for w in words if len(w) > 2 and w not in stop_words]
        
        return keywords[:10]  # Limit to 10 most relevant words

    @staticmethod
    async def search_relevant(
        session: AsyncSession,
        query: str,
        limit: int = 3,
    ) -> List[FAQItem]:
        """Search for relevant FAQ items using keyword-based text matching.
        
        Args:
            session: Database session
            query: User query text
            limit: Maximum number of results
            
        Returns:
            List of relevant FAQ items sorted by relevance
        """
        if not query or not query.strip():
            return []

        # Extract keywords from query
        keywords = FAQService._extract_keywords(query)
        
        if not keywords:
            return []
        
        # Build OR conditions for each keyword
        conditions = []
        for keyword in keywords:
            search_term = f"%{keyword}%"
            conditions.append(FAQItem.title.ilike(search_term))
            conditions.append(FAQItem.content.ilike(search_term))
            conditions.append(FAQItem.tags.ilike(search_term))
        
        # Execute search with OR conditions
        stmt = (
            select(FAQItem)
            .where(or_(*conditions))
            .limit(limit * 2)  # Get more results for scoring
        )
        
        result = await session.execute(stmt)
        items = list(result.scalars().all())
        
        # Simple relevance scoring: count keyword matches
        scored_items = []
        for item in items:
            score = 0
            item_text = f"{item.title} {item.content} {item.tags or ''}".lower()
            for keyword in keywords:
                score += item_text.count(keyword)
            scored_items.append((score, item))
        
        # Sort by score and return top N
        scored_items.sort(key=lambda x: x[0], reverse=True)
        return [item for score, item in scored_items[:limit]]

    @staticmethod
    def format_context(faq_items: List[FAQItem]) -> str:
        """Format FAQ items into context string for LLM.
        
        Args:
            faq_items: List of FAQ items
            
        Returns:
            Formatted context string
        """
        if not faq_items:
            return ""

        context_parts = ["Here is some relevant information from our knowledge base:\n"]
        
        for i, item in enumerate(faq_items, 1):
            context_parts.append(f"{i}. {item.title}")
            context_parts.append(f"   {item.content}\n")

        return "\n".join(context_parts)
