from typing import Annotated

from fastapi import APIRouter, Depends

from actmind.api.dependencies import DB
from actmind.core.config import Settings, get_settings
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.infrastructure.security import create_access_token, verify_password
from actmind.repositories.user_repository import UserRepository
from actmind.schemas.auth import LoginRequest, LoginResponse, UserView


router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    db: DB,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    user = await UserRepository(db).get_by_username(payload.username)
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(ErrorCode.AUTH_INVALID_CREDENTIALS, "用户名或密码错误", 401)
    token, expires_in = create_access_token(user.id, user.username, settings)
    return LoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserView(id=user.id, username=user.username),
    )

