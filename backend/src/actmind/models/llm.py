from collections.abc import AsyncIterator
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel


class ToolFunction(BaseModel):
    name: str
    description: str = ""
    parameters: dict[str, Any]


class ToolDefinition(BaseModel):
    type: Literal["function"] = "function"
    function: ToolFunction


class ToolCallFunction(BaseModel):
    name: str
    arguments: str


class ToolCall(BaseModel):
    id: str
    type: Literal["function"] = "function"
    function: ToolCallFunction


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
    name: str | None = None
    tool_calls: list[ToolCall] | None = None


class LLMRequest(BaseModel):
    messages: list[ChatMessage]
    temperature: float = 0.2
    model: str | None = None
    max_tokens: int | None = None


class LLMResponse(BaseModel):
    content: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class ToolCallingResponse(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCall] = []
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    name: str

    async def complete(self, request: LLMRequest) -> LLMResponse: ...

    def stream(self, request: LLMRequest) -> AsyncIterator[str]: ...

    async def structured_complete(
        self, request: LLMRequest, response_schema: type[T]
    ) -> T: ...

    async def complete_with_tools(
        self, request: LLMRequest, tools: list[ToolDefinition]
    ) -> ToolCallingResponse: ...
