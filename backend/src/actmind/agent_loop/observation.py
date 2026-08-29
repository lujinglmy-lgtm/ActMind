import json
from typing import Any

from actmind.tools.base import ToolExecution


def _success_summary(tool_name: str, data: dict[str, Any]) -> str:
    if tool_name == "get_order_detail":
        return f"订单状态为{data.get('order_status')}，商品为{data.get('product_name')}"
    if tool_name == "get_logistics":
        return f"物流状态为{data.get('status')}，最新位置为{data.get('latest_location')}"
    if tool_name == "get_refund_progress":
        return f"退款状态为{data.get('status')}"
    return "工具执行成功"


def build_observation(execution: ToolExecution, max_chars: int) -> dict[str, Any]:
    result = execution.result
    data = result.data or {}
    observation = {
        "tool": execution.tool_name,
        "success": result.success,
        "summary": (
            _success_summary(execution.tool_name, data) if result.success else result.message
        ),
        "data": data if result.success else None,
        "error_code": result.error_code,
        "retryable": result.retryable,
    }
    encoded = json.dumps(observation, ensure_ascii=False, separators=(",", ":"))
    if len(encoded) <= max_chars:
        return observation
    observation["summary"] = str(observation["summary"])[:200]
    observation["data"] = {"truncated": True}
    return observation


def observation_message(observation: dict[str, Any]) -> str:
    return json.dumps(observation, ensure_ascii=False, separators=(",", ":"))
