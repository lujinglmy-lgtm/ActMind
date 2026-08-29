from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.routing.llm_router import LLMRouter
from actmind.routing.models import LLMRouteDecision, RouteCandidate


class RepairingProvider:
    name = "repairing"

    def __init__(self):
        self.calls = 0

    async def structured_complete(self, request, response_schema):
        self.calls += 1
        if self.calls == 1:
            raise AppError(ErrorCode.LLM_INVALID_RESPONSE, "invalid", 502)
        return LLMRouteDecision(
            primary_intent="通用问答.未知意图",
            confidence=0.9,
            requires_clarification=False,
            reason="范围外请求",
        )


async def test_llm_router_repairs_invalid_json_and_forces_unknown_clarification() -> None:
    provider = RepairingProvider()
    router = LLMRouter(
        provider,
        {"通用问答.未知意图": "范围外请求"},
        fallback_intent="通用问答.未知意图",
        repair_retries=1,
    )
    decision = await router.rank(
        "帮我订机票",
        [],
        [
            RouteCandidate(
                intent="通用问答.未知意图",
                target_agent="general_agent",
                score=0.3,
            )
        ],
    )

    assert provider.calls == 2
    assert decision.primary_intent == "通用问答.未知意图"
    assert decision.requires_clarification is True
