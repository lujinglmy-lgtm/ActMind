from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from actmind.infrastructure.orm_models import AgentStepORM, MessageORM, RouteLogORM, SessionORM


class SessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: str, title: str | None = None) -> SessionORM:
        session = SessionORM(user_id=user_id, title=title)
        self.db.add(session)
        await self.db.flush()
        return session

    async def list_for_user(self, user_id: str) -> list[SessionORM]:
        result = await self.db.execute(
            select(SessionORM)
            .where(SessionORM.user_id == user_id)
            .order_by(SessionORM.updated_at.desc())
        )
        return list(result.scalars())

    async def get_for_user(
        self, session_id: str, user_id: str, *, with_messages: bool = False
    ) -> SessionORM | None:
        statement = select(SessionORM).where(
            SessionORM.id == session_id, SessionORM.user_id == user_id
        )
        if with_messages:
            statement = statement.options(selectinload(SessionORM.messages))
        result = await self.db.execute(statement)
        return result.scalar_one_or_none()

    async def delete(self, session: SessionORM) -> None:
        await self.db.execute(delete(AgentStepORM).where(AgentStepORM.session_id == session.id))
        await self.db.execute(delete(RouteLogORM).where(RouteLogORM.session_id == session.id))
        await self.db.execute(delete(MessageORM).where(MessageORM.session_id == session.id))
        await self.db.delete(session)
