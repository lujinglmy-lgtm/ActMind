from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CreateSessionRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class MessageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    role: str
    content: str
    agent_name: str | None
    intent: str | None
    trace_id: str | None
    created_at: datetime


class SessionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str | None
    status: str
    current_agent: str | None
    last_intent: str | None
    created_at: datetime
    updated_at: datetime


class SessionDetail(SessionView):
    messages: list[MessageView] = []


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class AgentStepView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    trace_id: str
    agent_name: str
    sequence_no: int
    loop_step: int
    state: str
    tool_name: str | None
    tool_arguments: dict[str, Any] | None
    tool_result: dict[str, Any] | None
    status: str
    error_code: str | None
    latency_ms: int | None
    prompt_tokens: int | None
    completion_tokens: int | None
    created_at: datetime
