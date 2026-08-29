from typing import Literal

from pydantic import BaseModel, Field


class IntentConfig(BaseModel):
    name: str
    target_agent: str
    description: str
    patterns: list[str] = []
    strong_pattern: bool = False
    examples: list[str] = Field(min_length=1)


class IntentConfigFile(BaseModel):
    intents: list[IntentConfig]


class RouteCandidate(BaseModel):
    intent: str
    target_agent: str
    score: float


class RouteResult(BaseModel):
    primary_intent: str
    secondary_intents: list[str] = []
    target_agent: str
    confidence: float = Field(ge=0, le=1)
    decision_source: Literal["pattern", "embedding", "llm"]
    candidates: list[RouteCandidate] = []
    requires_clarification: bool = False
    reason: str = ""


class LLMRouteDecision(BaseModel):
    primary_intent: str
    secondary_intents: list[str] = []
    confidence: float = Field(ge=0, le=1)
    requires_clarification: bool = False
    reason: str

