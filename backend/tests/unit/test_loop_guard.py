import pytest

from actmind.agent_loop.guard import LoopFuse, LoopGuard
from actmind.agent_loop.models import AgentLoopSettings, LoopRuntime
from actmind.models.llm import ToolCall, ToolCallFunction


def test_duplicate_tool_call_triggers_fuse() -> None:
    guard = LoopGuard(AgentLoopSettings(max_same_tool_calls=1))
    state = LoopRuntime(max_steps=6)
    call = ToolCall(
        id="call",
        function=ToolCallFunction(
            name="get_logistics", arguments='{"order_id":"AM20260001"}'
        ),
    )
    guard.register_call(state, call)
    with pytest.raises(LoopFuse, match="重复调用") as captured:
        guard.register_call(state, call)
    assert captured.value.code == "DUPLICATE_TOOL_CALL"


def test_consecutive_failures_trigger_fuse() -> None:
    guard = LoopGuard(AgentLoopSettings(max_consecutive_tool_failures=2))
    state = LoopRuntime(max_steps=6)
    guard.record_result(state, "ORDER_NOT_FOUND")
    with pytest.raises(LoopFuse) as captured:
        guard.record_result(state, "ORDER_NOT_FOUND")
    assert captured.value.code == "TOOL_FAILURE_LIMIT"


def test_max_steps_trigger_fuse() -> None:
    guard = LoopGuard(AgentLoopSettings(max_steps=2))
    state = LoopRuntime(max_steps=2, loop_step=2)
    with pytest.raises(LoopFuse) as captured:
        guard.check_before_plan(state)
    assert captured.value.code == "MAX_STEPS_EXCEEDED"


def test_token_budget_trigger_fuse() -> None:
    settings = AgentLoopSettings(max_total_tokens=1000)
    guard = LoopGuard(settings)
    state = LoopRuntime(max_steps=2, prompt_tokens=800, completion_tokens=200)
    with pytest.raises(LoopFuse) as captured:
        guard.check_after_usage(state)
    assert captured.value.code == "TOKEN_BUDGET_EXCEEDED"


def test_invalid_action_limit_has_specific_fuse_code() -> None:
    guard = LoopGuard(
        AgentLoopSettings(
            max_consecutive_invalid_actions=2,
            max_consecutive_tool_failures=3,
        )
    )
    state = LoopRuntime(max_steps=6)
    guard.record_result(state, "TOOL_ARGUMENTS_INVALID")
    with pytest.raises(LoopFuse) as captured:
        guard.record_result(state, "TOOL_ARGUMENTS_INVALID")
    assert captured.value.code == "INVALID_ACTION_LIMIT"
