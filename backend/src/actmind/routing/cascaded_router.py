import time

from actmind.routing.embedding_router import EmbeddingRouter
from actmind.routing.llm_router import LLMRouter
from actmind.routing.models import RouteResult
from actmind.routing.pattern_router import PatternRouter


class CascadedRouter:
    def __init__(
        self,
        *,
        pattern_router: PatternRouter,
        embedding_router: EmbeddingRouter,
        llm_router: LLMRouter,
        top_k: int,
        direct_threshold: float,
        min_margin: float,
        llm_min_confidence: float,
        fallback_agent: str,
        fallback_intent: str,
    ) -> None:
        self.pattern_router = pattern_router
        self.embedding_router = embedding_router
        self.llm_router = llm_router
        self.top_k = top_k
        self.direct_threshold = direct_threshold
        self.min_margin = min_margin
        self.llm_min_confidence = llm_min_confidence
        self.fallback_agent = fallback_agent
        self.fallback_intent = fallback_intent

    async def route(
        self, text: str, recent_messages: list[dict[str, str]]
    ) -> tuple[RouteResult, int]:
        started = time.perf_counter()
        direct, weak_scores = self.pattern_router.route(text)
        if direct:
            return direct, int((time.perf_counter() - started) * 1000)

        candidates = await self.embedding_router.candidates(
            text,
            weak_scores,
            self.top_k,
            required_intents={self.fallback_intent},
        )
        top = candidates[0]
        margin = top.score - candidates[1].score if len(candidates) > 1 else top.score
        if top.score >= self.direct_threshold and margin >= self.min_margin:
            result = RouteResult(
                primary_intent=top.intent,
                target_agent=top.target_agent,
                confidence=top.score,
                decision_source="embedding",
                candidates=candidates,
                reason="Embedding分数和候选分差达到直达阈值",
            )
            return result, int((time.perf_counter() - started) * 1000)

        decision = await self.llm_router.rank(text, recent_messages, candidates)
        selected = next(
            (item for item in candidates if item.intent == decision.primary_intent), candidates[0]
        )
        requires_clarification = (
            decision.requires_clarification or decision.confidence < self.llm_min_confidence
        )
        result = RouteResult(
            primary_intent=decision.primary_intent,
            secondary_intents=decision.secondary_intents,
            target_agent=self.fallback_agent if requires_clarification else selected.target_agent,
            confidence=decision.confidence,
            decision_source="llm",
            candidates=candidates,
            requires_clarification=requires_clarification,
            reason=decision.reason,
        )
        return result, int((time.perf_counter() - started) * 1000)
