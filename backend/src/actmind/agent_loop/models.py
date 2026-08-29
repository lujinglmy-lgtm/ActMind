from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentLoopSettings(BaseModel):
    max_steps: int = Field(default=6, ge=1, le=20)
    total_timeout_seconds: float = Field(default=60, gt=0, le=300)
    tool_timeout_seconds: float = Field(default=5, gt=0, le=60)
    max_total_tokens: int = Field(default=12000, ge=1000)
    max_final_tokens: int = Field(default=1200, ge=100)
    max_same_tool_calls: int = Field(default=1, ge=1)
    max_consecutive_tool_failures: int = Field(default=2, ge=1)
    max_consecutive_invalid_actions: int = Field(default=2, ge=1)
    max_observation_chars: int = Field(default=4000, ge=500)


class AgentEvent(BaseModel):
    kind: Literal["status", "delta", "step"]
    state: str | None = None
    stage: str | None = None
    message: str | None = None
    content: str | None = None
    loop_step: int = 0
    tool_name: str | None = None
    tool_arguments: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None
    status: str = "running"
    error_code: str | None = None
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass
class LoopRuntime:
    max_steps: int
    started_at: float = field(default_factory=perf_counter)
    loop_step: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    consecutive_tool_failures: int = 0
    consecutive_invalid_actions: int = 0
    call_counts: dict[str, int] = field(default_factory=dict)
    observations: list[dict[str, Any]] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens
