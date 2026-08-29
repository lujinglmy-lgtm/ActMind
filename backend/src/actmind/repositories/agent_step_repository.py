from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from actmind.agent_loop.models import AgentEvent
from actmind.infrastructure.orm_models import AgentStepORM


class AgentStepRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(
        self,
        *,
        trace_id: str,
        session_id: str,
        agent_name: str,
        sequence_no: int,
        event: AgentEvent,
    ) -> AgentStepORM:
        row = AgentStepORM(
            trace_id=trace_id,
            session_id=session_id,
            agent_name=agent_name,
            sequence_no=sequence_no,
            loop_step=event.loop_step,
            state=event.state or "UNKNOWN",
            tool_name=event.tool_name,
            tool_arguments=event.tool_arguments,
            tool_result=event.tool_result,
            status=event.status,
            error_code=event.error_code,
            latency_ms=event.latency_ms,
            prompt_tokens=event.prompt_tokens,
            completion_tokens=event.completion_tokens,
        )
        self.db.add(row)
        await self.db.flush()
        return row

    async def list_for_trace(self, session_id: str, trace_id: str) -> list[AgentStepORM]:
        result = await self.db.execute(
            select(AgentStepORM)
            .where(
                AgentStepORM.session_id == session_id,
                AgentStepORM.trace_id == trace_id,
            )
            .order_by(AgentStepORM.sequence_no)
        )
        return list(result.scalars())
