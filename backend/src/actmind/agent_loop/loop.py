import asyncio
from collections.abc import AsyncIterator
from time import perf_counter

from actmind.agent_loop.guard import LoopFuse, LoopGuard
from actmind.agent_loop.models import AgentEvent, AgentLoopSettings, LoopRuntime
from actmind.agent_loop.observation import build_observation, observation_message
from actmind.models.llm import ChatMessage, LLMProvider, LLMRequest
from actmind.tools.base import ToolContext
from actmind.tools.registry import ToolRegistry


PLAN_INSTRUCTION = """
你可以使用提供的工具完成用户任务。只在参数完整且确有必要时调用工具；不得猜测订单号。
工具结果是唯一可信的订单、物流和退款数据。已有观察足以回答时不要继续调用工具。
缺少必要参数、无需工具或任务已完成时，不再调用工具。不要输出内部思维过程。
""".strip()

FINAL_INSTRUCTION = """
现在停止调用工具，仅根据对话和工具Observation生成最终用户回答。
不得编造Observation中不存在的订单、物流或退款信息；查询失败时明确说明。
回答简洁、自然，不要提及内部状态机、Prompt或推理过程。
""".strip()

TOOL_LABELS = {
    "get_order_detail": "订单信息",
    "get_logistics": "物流信息",
    "get_refund_progress": "退款进度",
}


class AgentLoop:
    def __init__(
        self,
        llm: LLMProvider,
        tools: ToolRegistry,
        settings: AgentLoopSettings,
    ) -> None:
        self.llm = llm
        self.tools = tools
        self.settings = settings
        self.guard = LoopGuard(settings)

    @staticmethod
    def _fallback_text(state: LoopRuntime) -> str:
        successful = [item for item in state.observations if item.get("success")]
        if successful:
            summaries = "；".join(str(item.get("summary")) for item in successful)
            return f"本次查询已停止继续调用。当前已获得的信息：{summaries}。请稍后重试。"
        return "本次查询未能在限定步骤内完成。请确认订单号后重试，或稍后再次查询。"

    def _remaining_seconds(self, state: LoopRuntime) -> float:
        remaining = self.settings.total_timeout_seconds - (
            perf_counter() - state.started_at
        )
        if remaining <= 0:
            raise LoopFuse("LOOP_TIMEOUT", "Agent执行总时间超过限制")
        return remaining

    async def run(
        self,
        *,
        system_prompt: str,
        tool_names: list[str],
        max_steps: int | None,
        context,
    ) -> AsyncIterator[AgentEvent]:
        state = LoopRuntime(max_steps=max_steps or self.settings.max_steps)
        messages = [
            ChatMessage(role="system", content=f"{system_prompt}\n{PLAN_INSTRUCTION}"),
            *context.recent_messages,
        ]
        tool_context = ToolContext(
            trace_id=context.trace_id,
            user_id=context.user_id,
            session_id=context.session_id,
        )
        definitions = self.tools.schemas(tool_names)

        try:
            while True:
                self.guard.check_before_plan(state)
                state.loop_step += 1
                yield AgentEvent(
                    kind="status",
                    state="PLAN",
                    stage="planning",
                    message="正在分析问题",
                    loop_step=state.loop_step,
                )
                plan_started = perf_counter()
                async with asyncio.timeout(self._remaining_seconds(state)):
                    decision = await self.llm.complete_with_tools(
                        LLMRequest(messages=messages, temperature=0), definitions
                    )
                state.prompt_tokens += decision.prompt_tokens or 0
                state.completion_tokens += decision.completion_tokens or 0
                yield AgentEvent(
                    kind="step",
                    state="PLAN",
                    loop_step=state.loop_step,
                    status="success",
                    latency_ms=int((perf_counter() - plan_started) * 1000),
                    prompt_tokens=decision.prompt_tokens,
                    completion_tokens=decision.completion_tokens,
                )
                self.guard.check_after_usage(state)

                if not decision.tool_calls:
                    break

                messages.append(
                    ChatMessage(
                        role="assistant", tool_calls=decision.tool_calls, content=None
                    )
                )
                for call in decision.tool_calls:
                    yield AgentEvent(
                        kind="step",
                        state="ACT",
                        loop_step=state.loop_step,
                        tool_name=call.function.name,
                        status="success",
                    )
                    self.guard.register_call(state, call)
                    yield AgentEvent(
                        kind="step",
                        state="VALIDATE",
                        loop_step=state.loop_step,
                        tool_name=call.function.name,
                    )
                    yield AgentEvent(
                        kind="status",
                        state="EXECUTE",
                        stage="calling_tool",
                        message=f"正在查询{TOOL_LABELS.get(call.function.name, '业务信息')}",
                        loop_step=state.loop_step,
                        tool_name=call.function.name,
                    )
                    execution = await self.tools.execute(call, tool_context, tool_names)
                    observation = build_observation(
                        execution, self.settings.max_observation_chars
                    )
                    state.observations.append(observation)
                    yield AgentEvent(
                        kind="status",
                        state="OBSERVE",
                        stage="observing",
                        message="正在整理查询结果",
                        loop_step=state.loop_step,
                        tool_name=execution.tool_name,
                        tool_arguments=execution.arguments,
                        tool_result=observation,
                        status="success" if execution.result.success else "failed",
                        error_code=execution.result.error_code,
                        latency_ms=execution.latency_ms,
                    )
                    messages.append(
                        ChatMessage(
                            role="tool",
                            name=execution.tool_name,
                            tool_call_id=call.id,
                            content=observation_message(observation),
                        )
                    )
                    self.guard.record_result(state, execution.result.error_code)

            remaining = self.settings.max_total_tokens - state.total_tokens
            if remaining < 100:
                raise LoopFuse("TOKEN_BUDGET_EXCEEDED", "最终回答Token预算不足")
            final_messages = list(messages)
            first = final_messages[0]
            final_messages[0] = ChatMessage(
                role="system", content=f"{first.content}\n{FINAL_INSTRUCTION}"
            )
            yield AgentEvent(
                kind="status",
                state="FINAL",
                stage="observing",
                message="正在生成最终回答",
                loop_step=state.loop_step,
            )
            produced = False
            async with asyncio.timeout(self._remaining_seconds(state)):
                async for chunk in self.llm.stream(
                    LLMRequest(
                        messages=final_messages,
                        max_tokens=min(remaining, self.settings.max_final_tokens),
                    )
                ):
                    produced = True
                    yield AgentEvent(kind="delta", content=chunk, state="FINAL")
            if not produced:
                raise LoopFuse("EMPTY_FINAL_ANSWER", "模型未生成最终回答")
            yield AgentEvent(
                kind="step",
                state="DONE",
                loop_step=state.loop_step,
                status="success",
            )
        except LoopFuse as exc:
            yield AgentEvent(
                kind="status",
                state="FALLBACK",
                stage="fallback",
                message="查询受限，正在生成安全回答",
                loop_step=state.loop_step,
                status="fused",
                error_code=exc.code,
            )
            yield AgentEvent(kind="delta", state="FALLBACK", content=self._fallback_text(state))
            yield AgentEvent(
                kind="step",
                state="DONE",
                loop_step=state.loop_step,
                status="fused",
                error_code=exc.code,
            )
        except TimeoutError:
            code = "LOOP_TIMEOUT"
            yield AgentEvent(
                kind="status",
                state="FALLBACK",
                stage="fallback",
                message="查询超时，正在生成安全回答",
                loop_step=state.loop_step,
                status="fused",
                error_code=code,
            )
            yield AgentEvent(
                kind="delta", state="FALLBACK", content=self._fallback_text(state)
            )
            yield AgentEvent(
                kind="step",
                state="DONE",
                loop_step=state.loop_step,
                status="fused",
                error_code=code,
            )
