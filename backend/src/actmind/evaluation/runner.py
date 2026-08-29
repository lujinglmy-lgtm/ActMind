from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from pathlib import Path

from actmind.core.config import Settings
from actmind.core.container import RoutingSettings
from actmind.core.loaders import load_yaml
from actmind.evaluation.dataset import RouteEvaluationCase, dataset_fingerprint, load_dataset
from actmind.evaluation.metrics import acceptance_gates, calculate_metrics
from actmind.models.factory import create_embedding_provider, create_llm_provider
from actmind.routing.cascaded_router import CascadedRouter
from actmind.routing.embedding_router import EmbeddingRouter
from actmind.routing.llm_router import LLMRouter
from actmind.routing.models import IntentConfigFile, RouteCandidate, RouteResult
from actmind.routing.pattern_router import PatternRouter


def _case_fields(case: RouteEvaluationCase) -> dict:
    return {
        "id": case.id,
        "text": case.text,
        "expected_primary_intent": case.expected_primary_intent,
        "expected_secondary_intents": case.expected_secondary_intents,
        "expected_agent": case.expected_agent,
        "clarification_allowed": case.clarification_allowed,
        "tags": case.tags,
    }


def _result_fields(result: RouteResult, latency_ms: int) -> dict:
    return {
        "predicted_primary_intent": result.primary_intent,
        "predicted_secondary_intents": result.secondary_intents,
        "predicted_agent": result.target_agent,
        "confidence": result.confidence,
        "decision_source": result.decision_source,
        "requires_clarification": result.requires_clarification,
        "reason": result.reason,
        "candidates": [item.model_dump() for item in result.candidates],
        "latency_ms": latency_ms,
    }


class EvaluationRuntime:
    def __init__(
        self,
        settings: Settings,
        *,
        direct_threshold: float,
        min_margin: float,
        llm_min_confidence: float,
    ) -> None:
        intents_file = load_yaml(settings.config_dir / "intents.yaml", IntentConfigFile)
        routing = load_yaml(settings.config_dir / "routing.yaml", RoutingSettings)
        self.llm = create_llm_provider(settings)
        self.embedding = create_embedding_provider(settings)
        self.pattern = PatternRouter(intents_file.intents)
        self.embedding_router = EmbeddingRouter(self.embedding, intents_file.intents)
        self.llm_router = LLMRouter(
            self.llm,
            {item.name: item.description for item in intents_file.intents},
            fallback_intent=routing.fallback_intent,
            repair_retries=routing.llm.repair_retries,
        )
        self.router = CascadedRouter(
            pattern_router=self.pattern,
            embedding_router=self.embedding_router,
            llm_router=self.llm_router,
            top_k=routing.embedding.top_k,
            direct_threshold=direct_threshold,
            min_margin=min_margin,
            llm_min_confidence=llm_min_confidence,
            fallback_agent=routing.fallback_agent,
            fallback_intent=routing.fallback_intent,
        )
        self.top_k = routing.embedding.top_k

    async def initialize(self) -> None:
        await self.embedding_router.initialize()

    async def cascade(self, case: RouteEvaluationCase) -> dict:
        started = time.perf_counter()
        try:
            result, _ = await self.router.route(
                case.text, [item.model_dump() for item in case.recent_messages]
            )
            return {**_case_fields(case), **_result_fields(result, int((time.perf_counter() - started) * 1000))}
        except Exception as exc:
            return {**_case_fields(case), "error": f"{type(exc).__name__}: {exc}", "latency_ms": int((time.perf_counter() - started) * 1000)}

    async def probe(self, case: RouteEvaluationCase) -> dict:
        started = time.perf_counter()
        row = _case_fields(case)
        try:
            direct, weak_scores = self.pattern.route(case.text)
            if direct:
                return {
                    **row,
                    "pattern_result": direct.model_dump(),
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                }
            candidates = await self.embedding_router.candidates(
                case.text,
                weak_scores,
                self.top_k,
                required_intents={"通用问答.未知意图"},
            )
            decision = await self.llm_router.rank(
                case.text,
                [item.model_dump() for item in case.recent_messages],
                candidates,
            )
            return {
                **row,
                "candidates": [item.model_dump() for item in candidates],
                "llm_decision": decision.model_dump(),
                "latency_ms": int((time.perf_counter() - started) * 1000),
            }
        except Exception as exc:
            return {**row, "error": f"{type(exc).__name__}: {exc}", "latency_ms": int((time.perf_counter() - started) * 1000)}


async def run_evaluation(
    *,
    dataset_path: Path,
    provider: str,
    embedding_provider: str,
    mode: str,
    concurrency: int,
    direct_threshold: float,
    min_margin: float,
    llm_min_confidence: float,
) -> dict:
    settings = Settings(llm_provider=provider, embedding_provider=embedding_provider)
    runtime = EvaluationRuntime(
        settings,
        direct_threshold=direct_threshold,
        min_margin=min_margin,
        llm_min_confidence=llm_min_confidence,
    )
    await runtime.initialize()
    cases = load_dataset(dataset_path)
    semaphore = asyncio.Semaphore(concurrency)

    async def execute(case):
        async with semaphore:
            return await (runtime.probe(case) if mode == "probe" else runtime.cascade(case))

    rows = await asyncio.gather(*(execute(case) for case in cases))
    payload = {
        "metadata": {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "dataset": str(dataset_path),
            "dataset_sha256": dataset_fingerprint(dataset_path),
            "mode": mode,
            "llm_provider": provider,
            "llm_model": settings.llm_model if provider == "deepseek" else settings.qwen_model,
            "embedding_provider": embedding_provider,
            "embedding_model": settings.embedding_model if embedding_provider == "aliyun" else "mock",
            "thresholds": {
                "direct_threshold": direct_threshold,
                "min_margin": min_margin,
                "llm_min_confidence": llm_min_confidence,
            },
            "case_count": len(rows),
        },
        "cases": rows,
    }
    if mode == "cascade":
        payload["metrics"] = calculate_metrics(rows)
        payload["acceptance"] = acceptance_gates(payload["metrics"])
    return payload
