from actmind.routing.models import IntentConfig
from actmind.routing.pattern_router import PatternRouter


def test_strong_pattern_routes_directly() -> None:
    router = PatternRouter(
        [
            IntentConfig(
                name="订单售后.物流查询",
                target_agent="order_agent",
                description="物流",
                patterns=["物流|快递"],
                strong_pattern=True,
                examples=["查物流"],
            )
        ]
    )
    result, weak = router.route("帮我查一下快递")
    assert result is not None
    assert result.target_agent == "order_agent"
    assert result.decision_source == "pattern"
    assert weak == {}


def test_weak_pattern_does_not_stop_pipeline() -> None:
    router = PatternRouter(
        [
            IntentConfig(
                name="订单售后.退款政策",
                target_agent="order_agent",
                description="退款政策",
                patterns=["退款"],
                strong_pattern=False,
                examples=["退款规则"],
            )
        ]
    )
    result, weak = router.route("我想了解退款")
    assert result is None
    assert weak["订单售后.退款政策"] > 0

