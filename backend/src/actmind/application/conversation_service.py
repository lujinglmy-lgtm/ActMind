import json
from collections.abc import AsyncIterator
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from actmind.agents.base import AgentContext
from actmind.core.container import Container
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.domain.enums import MessageRole, SessionStatus
from actmind.models.llm import ChatMessage
from actmind.repositories.message_repository import MessageRepository
from actmind.repositories.agent_step_repository import AgentStepRepository
from actmind.repositories.route_log_repository import RouteLogRepository
from actmind.repositories.session_repository import SessionRepository


def sse(event: str, data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {payload}\n\n"


class ConversationService:
    def __init__(self, db: AsyncSession, container: Container):
        self.db = db
        self.container = container
        self.sessions = SessionRepository(db)
        self.messages = MessageRepository(db)
        self.route_logs = RouteLogRepository(db)
        self.agent_steps = AgentStepRepository(db)

    async def stream_message(
        self, user_id: str, session_id: str, content: str
    ) -> AsyncIterator[str]:
        trace_id = f"trace_{uuid4().hex}"
        yield sse("start", {"trace_id": trace_id})
        try:
            session = await self.sessions.get_for_user(session_id, user_id)
            if not session:
                raise AppError(ErrorCode.SESSION_NOT_FOUND, "会话不存在", 404)
            if session.status != SessionStatus.ACTIVE:
                raise AppError(ErrorCode.SESSION_CLOSED, "会话已经结束", 409)

            content = content.strip()
            if not content:
                raise AppError(ErrorCode.MESSAGE_EMPTY, "消息不能为空")
            if len(content) > self.container.routing_settings.message_max_length:
                raise AppError(ErrorCode.MESSAGE_TOO_LONG, "消息长度超过限制")

            await self.messages.add(session_id, MessageRole.USER, content, trace_id)
            await self.db.commit()
            recent_rows = await self.messages.recent(
                session_id, self.container.routing_settings.recent_message_limit
            )
            recent_dicts = [{"role": row.role, "content": row.content} for row in recent_rows]
            route, latency_ms = await self.container.router.route(content, recent_dicts)
            session.current_agent = route.target_agent
            session.last_intent = route.primary_intent
            await self.route_logs.add(trace_id, session_id, route, latency_ms)
            await self.db.commit()

            yield sse(
                "route",
                {
                    "intent": route.primary_intent,
                    "secondary_intents": route.secondary_intents,
                    "agent": route.target_agent,
                    "confidence": route.confidence,
                    "source": route.decision_source,
                    "requires_clarification": route.requires_clarification,
                },
            )

            agent = self.container.agents.get(route.target_agent)
            context = AgentContext(
                trace_id=trace_id,
                user_id=user_id,
                session_id=session_id,
                current_message=content,
                recent_messages=[ChatMessage(**item) for item in recent_dicts],
                route_result=route,
            )
            chunks: list[str] = []
            sequence_no = 0
            async for event in agent.run(context):
                if event.kind in {"status", "step"}:
                    sequence_no += 1
                    await self.agent_steps.add(
                        trace_id=trace_id,
                        session_id=session_id,
                        agent_name=agent.name,
                        sequence_no=sequence_no,
                        event=event,
                    )
                    await self.db.commit()
                if event.kind == "status":
                    yield sse(
                        "agent_status",
                        {
                            "stage": event.stage,
                            "message": event.message,
                            "tool": event.tool_name,
                            "step": event.loop_step,
                        },
                    )
                elif event.kind == "delta" and event.content:
                    chunks.append(event.content)
                    yield sse("delta", {"content": event.content})

            answer = "".join(chunks).strip()
            if not answer:
                raise AppError(ErrorCode.LLM_INVALID_RESPONSE, "模型未返回有效内容", 502)
            message = await self.messages.add(
                session_id,
                MessageRole.ASSISTANT,
                answer,
                trace_id,
                agent_name=agent.name,
                intent=route.primary_intent,
            )
            await self.db.commit()
            yield sse("complete", {"message_id": message.id, "trace_id": trace_id})
        except AppError as exc:
            await self.db.rollback()
            yield sse(
                "error", {"code": exc.code, "message": exc.message, "trace_id": trace_id}
            )
        except Exception:
            await self.db.rollback()
            yield sse(
                "error",
                {
                    "code": ErrorCode.INTERNAL_ERROR,
                    "message": "系统处理失败，请稍后重试",
                    "trace_id": trace_id,
                },
            )
