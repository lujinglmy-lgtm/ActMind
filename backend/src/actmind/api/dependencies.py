from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from actmind.core.config import Settings, get_settings
from actmind.core.container import Container
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.infrastructure.database import get_db
from actmind.infrastructure.orm_models import UserORM
from actmind.infrastructure.security import decode_access_token
from actmind.repositories.user_repository import UserRepository


bearer = HTTPBearer(auto_error=False)
DB = Annotated[AsyncSession, Depends(get_db)]


def get_container(request: Request) -> Container:
    return request.app.state.container


async def get_current_user(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserORM:
    if not credentials:
        raise AppError(ErrorCode.AUTH_INVALID_TOKEN, "请先登录", 401)
    payload = decode_access_token(credentials.credentials, settings)
    user = await UserRepository(db).get_by_id(payload["sub"])
    if not user or user.status != "active":
        raise AppError(ErrorCode.AUTH_INVALID_TOKEN, "无效的登录用户", 401)
    return user


CurrentUser = Annotated[UserORM, Depends(get_current_user)]
AppContainer = Annotated[Container, Depends(get_container)]

