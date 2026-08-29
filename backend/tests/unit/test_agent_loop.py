import asyncio

from actmind.agent_loop.loop import AgentLoop
from actmind.agent_loop.models import AgentLoopSettings
from actmind.agents.base import AgentContext
from actmind.core.config import BACKEND_ROOT
from actmind.models.llm import ChatMessage
from actmind.models.providers.mock import MockLLMProvider
from actmind.routing.models import RouteResult
from actmind.tools.order.repository import MockOrderRepository
from actmind.tools.order.tools import GetLogisticsTool, GetOrderDetailTool
from actmind.tools.registry import ToolRegistry


def build_loop() -> AgentLoop:
    repository = MockOrderRepository(BACKEND_ROOT / "data" / "mock_orders.yaml")
    registry = ToolRegistry()
    registry.register(GetOrderDetailTool(repository))
    registry.register(GetLogisticsTool(repository))
    return AgentLoop(MockLLMProvider(), registry, AgentLoopSettings())


async def test_agent_loop_executes_multiple_tools_and_streams_grounded_answer() -> None:
    query = "订单 AM20260001 现在是什么状态，快递到哪里了？"
    context = AgentContext(
        trace_id="trace",
        user_id="user",
        session_id="session",
        current_message=query,
        recent_messages=[ChatMessage(role="user", content=query)],
        route_result=RouteResult(
            primary_intent="订单售后.订单状态",
            target_agent="order_agent",
            confidence=1,
            decision_source="pattern",
        ),
    )
    events = [
        event
        async for event in build_loop().run(
            system_prompt="你是订单售后Agent",
            tool_names=["get_order_detail", "get_logistics"],
            max_steps=6,
            context=context,
        )
    ]
    observed_tools = [event.tool_name for event in events if event.state == "OBSERVE"]
    answer = "".join(event.content or "" for event in events if event.kind == "delta")
    assert observed_tools == ["get_order_detail", "get_logistics"]
    assert "shipped" in answer
    assert "上海转运中心" in answer


async def test_agent_loop_asks_for_missing_order_id_without_tool() -> None:
    query = "帮我查一下退款进度"
    context = AgentContext(
        trace_id="trace",
        user_id="user",
        session_id="session",
        current_message=query,
        recent_messages=[ChatMessage(role="user", content=query)],
        route_result=RouteResult(
            primary_intent="订单售后.退款进度",
            target_agent="order_agent",
            confidence=1,
            decision_source="pattern",
        ),
    )
    events = [
        event
        async for event in build_loop().run(
            system_prompt="你是订单售后Agent",
            tool_names=["get_order_detail", "get_logistics"],
            max_steps=6,
            context=context,
        )
    ]
    assert not [event for event in events if event.state == "OBSERVE"]
    answer = "".join(event.content or "" for event in events if event.kind == "delta")
    assert "订单号" in answer


class SlowPlanningProvider(MockLLMProvider):
    async def complete_with_tools(self, request, tools):
        await asyncio.sleep(0.05)
        return await super().complete_with_tools(request, tools)


async def test_agent_loop_total_timeout_returns_safe_fallback() -> None:
    repository = MockOrderRepository(BACKEND_ROOT / "data" / "mock_orders.yaml")
    registry = ToolRegistry()
    registry.register(GetOrderDetailTool(repository))
    loop = AgentLoop(
        SlowPlanningProvider(),
        registry,
        AgentLoopSettings(total_timeout_seconds=0.01),
    )
    query = "查询订单 AM20260001 状态"
    context = AgentContext(
        trace_id="trace",
        user_id="user",
        session_id="session",
        current_message=query,
        recent_messages=[ChatMessage(role="user", content=query)],
        route_result=RouteResult(
            primary_intent="订单售后.订单状态",
            target_agent="order_agent",
            confidence=1,
            decision_source="pattern",
        ),
    )
    events = [
        event
        async for event in loop.run(
            system_prompt="你是订单售后Agent",
            tool_names=["get_order_detail"],
            max_steps=6,
            context=context,
        )
    ]
    assert any(event.error_code == "LOOP_TIMEOUT" for event in events)
    assert "稍后再次查询" in "".join(
        event.content or "" for event in events if event.kind == "delta"
    )
