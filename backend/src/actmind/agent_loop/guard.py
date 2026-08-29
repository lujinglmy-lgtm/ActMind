import json
from time import perf_counter

from actmind.agent_loop.models import AgentLoopSettings, LoopRuntime
from actmind.models.llm import ToolCall


class LoopFuse(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class LoopGuard:
    def __init__(self, settings: AgentLoopSettings) -> None:
        self.settings = settings

    def check_before_plan(self, state: LoopRuntime) -> None:
        if state.loop_step >= state.max_steps:
            raise LoopFuse("MAX_STEPS_EXCEEDED", "已达到最大推理步数")
        if perf_counter() - state.started_at >= self.settings.total_timeout_seconds:
            raise LoopFuse("LOOP_TIMEOUT", "Agent执行总时间超过限制")
        if state.total_tokens >= self.settings.max_total_tokens:
            raise LoopFuse("TOKEN_BUDGET_EXCEEDED", "Agent Token预算已用尽")

    def check_after_usage(self, state: LoopRuntime) -> None:
        if state.total_tokens >= self.settings.max_total_tokens:
            raise LoopFuse("TOKEN_BUDGET_EXCEEDED", "Agent Token预算已用尽")

    @staticmethod
    def signature(call: ToolCall) -> str:
        try:
            arguments = json.loads(call.function.arguments)
            normalized = json.dumps(
                arguments, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
        except (json.JSONDecodeError, TypeError):
            normalized = call.function.arguments.strip()
        return f"{call.function.name}:{normalized}"

    def register_call(self, state: LoopRuntime, call: ToolCall) -> None:
        signature = self.signature(call)
        count = state.call_counts.get(signature, 0)
        if count >= self.settings.max_same_tool_calls:
            raise LoopFuse("DUPLICATE_TOOL_CALL", "检测到相同工具和参数的重复调用")
        state.call_counts[signature] = count + 1

    def record_result(self, state: LoopRuntime, error_code: str | None) -> None:
        if not error_code:
            state.consecutive_tool_failures = 0
            state.consecutive_invalid_actions = 0
            return

        state.consecutive_tool_failures += 1
        if error_code in {"TOOL_ARGUMENTS_INVALID", "TOOL_NOT_FOUND"}:
            state.consecutive_invalid_actions += 1
        else:
            state.consecutive_invalid_actions = 0

        if (
            state.consecutive_invalid_actions
            >= self.settings.max_consecutive_invalid_actions
        ):
            raise LoopFuse("INVALID_ACTION_LIMIT", "连续产生无效工具行动")
        if (
            state.consecutive_tool_failures
            >= self.settings.max_consecutive_tool_failures
        ):
            raise LoopFuse("TOOL_FAILURE_LIMIT", "连续工具调用失败次数超过限制")
