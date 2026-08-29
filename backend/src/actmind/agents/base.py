from abc import ABC
from collections.abc import AsyncIterator

from pydantic import BaseModel, Field

from actmind.agent_loop.loop import AgentLoop
from actmind.agent_loop.models import AgentEvent
from actmind.models.llm import ChatMessage, LLMProvider, LLMRequest
from actmind.routing.models import RouteResult


class AgentConfig(BaseModel):
    name: str
    display_name: str
    supported_intents: list[str]
    system_prompt: str
    tools: list[str] = Field(default_factory=list)
    max_steps: int | None = Field(default=None, ge=1, le=20)


class AgentConfigFile(BaseModel):
    agents: list[AgentConfig]


class AgentContext(BaseModel):
    trace_id: str
    user_id: str
    session_id: str
    current_message: str
    recent_messages: list[ChatMessage]
    route_result: RouteResult


class BaseAgent(ABC):
    def __init__(
        self,
        config: AgentConfig,
        llm: LLMProvider,
        agent_loop: AgentLoop | None = None,
    ):
        self.name = config.name
        self.display_name = config.display_name
        self.supported_intents = set(config.supported_intents)
        self.system_prompt = config.system_prompt
        self.tool_names = config.tools
        self.max_steps = config.max_steps
        self.llm = llm
        self.agent_loop = agent_loop

    async def run(self, context: AgentContext) -> AsyncIterator[AgentEvent]:
        prompt = self.system_prompt
        if context.route_result.requires_clarification:
            prompt += "\n当前意图置信度不足，只提出一个用于确定用户诉求的澄清问题。"
        if self.tool_names and self.agent_loop and not context.route_result.requires_clarification:
            async for event in self.agent_loop.run(
                system_prompt=prompt,
                tool_names=self.tool_names,
                max_steps=self.max_steps,
                context=context,
            ):
                yield event
            return

        yield AgentEvent(
            kind="status", state="FINAL", stage="planning", message="正在分析问题"
        )
        messages = [ChatMessage(role="system", content=prompt), *context.recent_messages]
        request = LLMRequest(messages=messages)
        async for chunk in self.llm.stream(request):
            yield AgentEvent(kind="delta", state="FINAL", content=chunk)
        yield AgentEvent(kind="step", state="DONE", status="success")

    async def stream(self, context: AgentContext) -> AsyncIterator[str]:
        async for event in self.run(context):
            if event.kind == "delta" and event.content:
                yield event.content
