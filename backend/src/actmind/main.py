from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from actmind.api.routes import auth, health, sessions
from actmind.core.config import get_settings
from actmind.core.container import build_container
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.infrastructure.database import engine, session_factory
from actmind.infrastructure.orm_models import Base, UserORM
from actmind.infrastructure.security import hash_password


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with session_factory() as db:
        existing = await db.execute(select(UserORM).where(UserORM.username == settings.demo_username))
        if not existing.scalar_one_or_none():
            db.add(
                UserORM(
                    username=settings.demo_username,
                    password_hash=hash_password(settings.demo_password),
                )
            )
            await db.commit()
    app.state.container = await build_container(settings)
    yield
    await engine.dispose()


app = FastAPI(title="ActMind API", version="0.2.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    trace_id = request.headers.get("x-trace-id", f"trace_{uuid4().hex}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "trace_id": trace_id}},
    )


@app.exception_handler(Exception)
async def handle_unknown_error(request: Request, exc: Exception) -> JSONResponse:
    trace_id = request.headers.get("x-trace-id", f"trace_{uuid4().hex}")
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": ErrorCode.INTERNAL_ERROR,
                "message": "系统处理失败，请稍后重试",
                "trace_id": trace_id,
            }
        },
    )


app.include_router(health.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(sessions.router, prefix="/api/v1")
