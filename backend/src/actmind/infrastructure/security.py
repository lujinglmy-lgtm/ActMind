from datetime import datetime, timedelta, timezone

import jwt
from jwt import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash

from actmind.core.config import Settings
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError


password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return password_hash.verify(password, encoded)


def create_access_token(user_id: str, username: str, settings: Settings) -> tuple[str, int]:
    expires = timedelta(minutes=settings.jwt_expire_minutes)
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "username": username, "iat": now, "exp": now + expires}
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires.total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except ExpiredSignatureError as exc:
        raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "登录已过期，请重新登录", 401) from exc
    except InvalidTokenError as exc:
        raise AppError(ErrorCode.AUTH_INVALID_TOKEN, "无效的登录凭证", 401) from exc

