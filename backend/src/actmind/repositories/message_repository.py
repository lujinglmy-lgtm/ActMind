from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from actmind.infrastructure.orm_models import MessageORM


class MessageRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(
        self,
        session_id: str,
        role: str,
        content: str,
        trace_id: str,
        agent_name: str | None = None,
        intent: str | None = None,
    ) -> MessageORM:
        message = MessageORM(
            session_id=session_id,
            role=role,
            content=content,
            trace_id=trace_id,
            agent_name=agent_name,
            intent=intent,
        )
        self.db.add(message)
        await self.db.flush()
        return message

    async def recent(self, session_id: str, limit: int) -> list[MessageORM]:
        result = await self.db.execute(
            select(MessageORM)
            .where(MessageORM.session_id == session_id)
            .order_by(MessageORM.created_at.desc())
            .limit(limit)
        )
        return list(reversed(list(result.scalars())))

