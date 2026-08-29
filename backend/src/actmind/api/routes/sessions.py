from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse

from actmind.api.dependencies import AppContainer, CurrentUser, DB
from actmind.application.conversation_service import ConversationService
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.domain.enums import SessionStatus
from actmind.repositories.session_repository import SessionRepository
from actmind.repositories.agent_step_repository import AgentStepRepository
from actmind.schemas.session import (
    AgentStepView,
    CreateSessionRequest,
    RenameSessionRequest,
    SendMessageRequest,
    SessionDetail,
    SessionView,
)


router = APIRouter(prefix="/sessions", tags=["会话"])


@router.post("", response_model=SessionView, status_code=201)
async def create_session(
    payload: CreateSessionRequest, db: DB, current_user: CurrentUser
) -> SessionView:
    session = await SessionRepository(db).create(current_user.id, payload.title)
    await db.commit()
    await db.refresh(session)
    return SessionView.model_validate(session)


@router.get("", response_model=list[SessionView])
async def list_sessions(db: DB, current_user: CurrentUser) -> list[SessionView]:
    rows = await SessionRepository(db).list_for_user(current_user.id)
    return [SessionView.model_validate(row) for row in rows]


@router.get("/{session_id}", response_model=SessionDetail)
async def get_session(session_id: str, db: DB, current_user: CurrentUser) -> SessionDetail:
    session = await SessionRepository(db).get_for_user(
        session_id, current_user.id, with_messages=True
    )
    if not session:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
    return SessionDetail.model_validate(session)


@router.patch("/{session_id}", response_model=SessionView)
async def rename_session(
    session_id: str,
    payload: RenameSessionRequest,
    db: DB,
    current_user: CurrentUser,
) -> SessionView:
    repository = SessionRepository(db)
    session = await repository.get_for_user(session_id, current_user.id)
    if not session:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
    session.title = payload.title.strip()
    if not session.title:
        raise AppError(ErrorCode.MESSAGE_EMPTY, "会话名称不能为空")
    await db.commit()
    await db.refresh(session)
    return SessionView.model_validate(session)


@router.delete("/{session_id}", status_code=204)
async def delete_session(session_id: str, db: DB, current_user: CurrentUser) -> Response:
    repository = SessionRepository(db)
    session = await repository.get_for_user(session_id, current_user.id)
    if not session:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
    await repository.delete(session)
    await db.commit()
    return Response(status_code=204)


@router.post("/{session_id}/close", response_model=SessionView)
async def close_session(session_id: str, db: DB, current_user: CurrentUser) -> SessionView:
    session = await SessionRepository(db).get_for_user(session_id, current_user.id)
    if not session:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
    session.status = SessionStatus.CLOSED
    await db.commit()
    await db.refresh(session)
    return SessionView.model_validate(session)


@router.get("/{session_id}/traces/{trace_id}/steps", response_model=list[AgentStepView])
async def list_agent_steps(
    session_id: str,
    trace_id: str,
    db: DB,
    current_user: CurrentUser,
) -> list[AgentStepView]:
    session = await SessionRepository(db).get_for_user(session_id, current_user.id)
    if not session:
        raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
    rows = await AgentStepRepository(db).list_for_trace(session_id, trace_id)
    return [AgentStepView.model_validate(row) for row in rows]


@router.post("/{session_id}/messages/stream")
async def stream_message(
    session_id: str,
    payload: SendMessageRequest,
    db: DB,
    current_user: CurrentUser,
    container: AppContainer,
) -> StreamingResponse:
    service = ConversationService(db, container)
    return StreamingResponse(
        service.stream_message(current_user.id, session_id, payload.content),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
