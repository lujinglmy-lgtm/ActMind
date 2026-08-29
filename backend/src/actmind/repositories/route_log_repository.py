from sqlalchemy.ext.asyncio import AsyncSession

from actmind.infrastructure.orm_models import RouteLogORM
from actmind.routing.models import RouteResult


class RouteLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(
        self, trace_id: str, session_id: str, route: RouteResult, latency_ms: int
    ) -> RouteLogORM:
        row = RouteLogORM(
            trace_id=trace_id,
            session_id=session_id,
            primary_intent=route.primary_intent,
            secondary_intents=route.secondary_intents,
            target_agent=route.target_agent,
            confidence=route.confidence,
            decision_source=route.decision_source,
            candidates=[item.model_dump() for item in route.candidates],
            reason=route.reason,
            latency_ms=latency_ms,
        )
        self.db.add(row)
        await self.db.flush()
        return row

