from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class ToolContext(BaseModel):
    trace_id: str
    user_id: str
    session_id: str


class ToolResult(BaseModel):
    success: bool
    data: dict[str, Any] | None = None
    message: str
    error_code: str | None = None
    retryable: bool = False


class ToolExecution(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    result: ToolResult
    latency_ms: int


class BaseTool(ABC):
    name: str
    description: str
    args_model: type[BaseModel]
    result_model: type[BaseModel]
    timeout_seconds: float = 5

    @abstractmethod
    async def execute(self, context: ToolContext, arguments: BaseModel) -> BaseModel:
        raise NotImplementedError
