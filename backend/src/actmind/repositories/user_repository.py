from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from actmind.infrastructure.orm_models import UserORM


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_username(self, username: str) -> UserORM | None:
        result = await self.db.execute(select(UserORM).where(UserORM.username == username))
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: str) -> UserORM | None:
        return await self.db.get(UserORM, user_id)

    async def add(self, user: UserORM) -> UserORM:
        self.db.add(user)
        await self.db.flush()
        return user

