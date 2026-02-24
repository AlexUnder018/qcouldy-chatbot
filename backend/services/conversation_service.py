"""Conversation service — CRUD operations with ownership checks."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.logging import get_logger
from db.models import Conversation, User

logger = get_logger(__name__)


class ConversationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, owner: User, title: str | None = None) -> Conversation:
        """Create a new conversation for the given user."""
        # Use default title if none provided
        if not title:
            title = "New Chat"
        conv = Conversation(owner_user_id=owner.id, title=title)
        self.db.add(conv)
        await self.db.commit()
        await self.db.refresh(conv)
        logger.info(
            "conversation_created",
            conversation_id=str(conv.id),
            user_id=str(owner.id),
        )
        return conv

    async def list_for_user(
        self, user: User, page: int = 1, limit: int = 20
    ) -> tuple[list[Conversation], int]:
        """Return paginated conversations owned by the user."""
        offset = (page - 1) * limit

        count_q = select(func.count()).where(
            Conversation.owner_user_id == user.id
        ).select_from(Conversation)
        total = (await self.db.execute(count_q)).scalar() or 0

        items_q = (
            select(Conversation)
            .where(Conversation.owner_user_id == user.id)
            .order_by(Conversation.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.db.execute(items_q)
        items = list(result.scalars().all())
        return items, total

    async def get_by_id(
        self, conversation_id: UUID, user: User
    ) -> Conversation | None:
        """Get a conversation by ID with messages, checking ownership."""
        result = await self.db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == conversation_id)
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            return None
        if conv.owner_user_id != user.id and user.role != "admin":
            return None
        return conv

    async def delete(self, conversation_id: UUID, user: User) -> bool:
        """Delete a conversation. Returns True if deleted, False if not found/forbidden."""
        result = await self.db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            return False
        if conv.owner_user_id != user.id and user.role != "admin":
            return False

        await self.db.delete(conv)
        await self.db.commit()
        logger.info(
            "conversation_deleted",
            conversation_id=str(conversation_id),
            user_id=str(user.id),
        )
        return True
