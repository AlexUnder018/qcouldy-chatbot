import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from db.models import Conversation, Message, User
from workers.tasks import generate_reply


class MessageService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_user_message(self, conversation_id: uuid.UUID, content: str, role: str = "user") -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            status="done"  # User messages are always done immediately
        )
        self.db.add(message)
        await self.db.flush()
        return message

    async def create_assistant_message(self, conversation_id: uuid.UUID, status: str = "queued") -> Message:
        message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content="",
            status=status
        )
        self.db.add(message)
        await self.db.flush()
        return message

    async def send_message(self, conversation_id: uuid.UUID, user_text: str) -> uuid.UUID:
        # 1. Verify conversation exists
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        result = await self.db.execute(stmt)
        conversation = result.scalars().first()
        if not conversation:
            return None

        # 2. Create User message
        await self.create_user_message(conversation_id, user_text)

        # 3. Create Assistant message (queued)
        assistant_msg = await self.create_assistant_message(conversation_id)

        # 4. Commit to save IDs
        await self.db.commit()

        # 5. Trigger background task
        generate_reply.delay(str(assistant_msg.id))

        return assistant_msg.id

    async def get_by_id(self, message_id: uuid.UUID) -> Message | None:
        stmt = select(Message).where(Message.id == message_id)
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def list_by_conversation(self, conversation_id: uuid.UUID, page: int = 1, limit: int = 20) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()
