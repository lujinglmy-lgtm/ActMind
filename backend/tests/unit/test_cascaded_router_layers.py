from actmind.routing.cascaded_router import CascadedRouter
from actmind.routing.models import LLMRouteDecision, RouteCandidate, RouteResult


class PatternStub:
    def __init__(self, result=None):
        self.result = result

    def route(self, text):
        return self.result, {}


class EmbeddingStub:
    def __init__(self, candidates):
        self.result = candidates

    async def candidates(self, text, weak_scores, top_k, required_intents=None):
        return self.result[:top_k]


class LLMStub:
    def __init__(self, decision):
        self.decision = decision

    async def rank(self, text, recent_messages, candidates):
        return self.decision


def router(pattern, candidates, decision):
    return CascadedRouter(
        pattern_router=PatternStub(pattern),
        embedding_router=EmbeddingStub(candidates),
        llm_router=LLMStub(decision),
        top_k=3,
        direct_threshold=0.82,
        min_margin=0.08,
        llm_min_confidence=0.65,
        fallback_agent="general_agent",
        fallback_intent="通用问答.未知意图",
    )


async def test_pattern_layer_has_priority() -> None:
    direct = RouteResult(
        primary_intent="通用问答.问候",
        target_agent="general_agent",
        confidence=1,
        decision_source="pattern",
    )
    result, _ = await router(direct, [], None).route("你好", [])
    assert result.decision_source == "pattern"


async def test_embedding_layer_directs_high_score_and_margin() -> None:
    candidates = [
        RouteCandidate(intent="订单售后.物流查询", target_agent="order_agent", score=0.91),
        RouteCandidate(intent="订单售后.订单状态", target_agent="order_agent", score=0.70),
    ]
    result, _ = await router(None, candidates, None).route("包裹到哪了", [])
    assert result.decision_source == "embedding"
    assert result.primary_intent == "订单售后.物流查询"


async def test_llm_layer_reranks_ambiguous_candidates() -> None:
    candidates = [
        RouteCandidate(intent="订单售后.退款政策", target_agent="order_agent", score=0.78),
        RouteCandidate(intent="订单售后.退款进度", target_agent="order_agent", score=0.76),
    ]
    decision = LLMRouteDecision(
        primary_intent="订单售后.退款进度",
        confidence=0.9,
        reason="用户询问已提交退款的到账时间",
    )
    result, _ = await router(None, candidates, decision).route("钱怎么还没到账", [])
    assert result.decision_source == "llm"
    assert result.primary_intent == "订单售后.退款进度"


async def test_low_confidence_llm_uses_clarification_fallback() -> None:
    candidates = [
        RouteCandidate(intent="订单售后.退款政策", target_agent="order_agent", score=0.50),
        RouteCandidate(intent="通用问答.未知意图", target_agent="general_agent", score=0.49),
    ]
    decision = LLMRouteDecision(
        primary_intent="订单售后.退款政策",
        confidence=0.4,
        requires_clarification=True,
        reason="诉求不明确",
    )
    result, _ = await router(None, candidates, decision).route("这个怎么办", [])
    assert result.decision_source == "llm"
    assert result.requires_clarification is True
    assert result.target_agent == "general_agent"
