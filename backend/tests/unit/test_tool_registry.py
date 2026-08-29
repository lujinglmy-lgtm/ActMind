import asyncio
import json

from pydantic import BaseModel

from actmind.core.config import BACKEND_ROOT
from actmind.models.llm import ToolCall, ToolCallFunction
from actmind.tools.base import BaseTool, ToolContext
from actmind.tools.order.repository import MockOrderRepository
from actmind.tools.order.tools import GetLogisticsTool, GetOrderDetailTool
from actmind.tools.registry import ToolRegistry


def build_registry() -> ToolRegistry:
    repository = MockOrderRepository(BACKEND_ROOT / "data" / "mock_orders.yaml")
    registry = ToolRegistry()
    registry.register(GetOrderDetailTool(repository))
    registry.register(GetLogisticsTool(repository))
    return registry


def call(name: str, arguments: dict | str) -> ToolCall:
    payload = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return ToolCall(
        id="call_test",
        function=ToolCallFunction(name=name, arguments=payload),
    )


async def test_registry_validates_and_executes_order_tool() -> None:
    registry = build_registry()
    execution = await registry.execute(
        call("get_order_detail", {"order_id": "AM20260001"}),
        ToolContext(trace_id="trace", user_id="user", session_id="session"),
        ["get_order_detail"],
    )
    assert execution.result.success is True
    assert execution.result.data["order_status"] == "shipped"


async def test_registry_rejects_invalid_arguments_and_unavailable_tool() -> None:
    registry = build_registry()
    context = ToolContext(trace_id="trace", user_id="user", session_id="session")
    invalid = await registry.execute(
        call("get_order_detail", {"order_id": "123"}), context, ["get_order_detail"]
    )
    unavailable = await registry.execute(
        call("get_logistics", {"order_id": "AM20260001"}),
        context,
        ["get_order_detail"],
    )
    assert invalid.result.error_code == "TOOL_ARGUMENTS_INVALID"
    assert unavailable.result.error_code == "TOOL_NOT_FOUND"


async def test_order_business_error_is_standardized() -> None:
    registry = build_registry()
    execution = await registry.execute(
        call("get_logistics", {"order_id": "AM20260002"}),
        ToolContext(trace_id="trace", user_id="user", session_id="session"),
        ["get_logistics"],
    )
    assert execution.result.success is False
    assert execution.result.error_code == "ORDER_NOT_SHIPPED"


class EmptyArgs(BaseModel):
    pass


class EmptyResult(BaseModel):
    ok: bool


class SlowTool(BaseTool):
    name = "slow_tool"
    description = "test"
    args_model = EmptyArgs
    result_model = EmptyResult
    timeout_seconds = 0.01

    async def execute(self, context, arguments):
        await asyncio.sleep(0.05)
        return EmptyResult(ok=True)


async def test_registry_converts_tool_timeout() -> None:
    registry = ToolRegistry()
    registry.register(SlowTool())
    execution = await registry.execute(
        call("slow_tool", {}),
        ToolContext(trace_id="trace", user_id="user", session_id="session"),
        ["slow_tool"],
    )
    assert execution.result.error_code == "TOOL_TIMEOUT"
