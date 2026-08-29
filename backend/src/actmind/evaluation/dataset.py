from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class EvaluationMessage(BaseModel):
    role: str
    content: str


class RouteEvaluationCase(BaseModel):
    id: str
    text: str
    recent_messages: list[EvaluationMessage] = Field(default_factory=list)
    expected_primary_intent: str
    expected_secondary_intents: list[str] = Field(default_factory=list)
    expected_agent: str
    clarification_allowed: bool = False
    tags: list[str] = Field(default_factory=list)


def load_dataset(path: Path) -> list[RouteEvaluationCase]:
    rows: list[RouteEvaluationCase] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = RouteEvaluationCase.model_validate_json(line)
        if row.id in seen:
            raise ValueError(f"duplicate case id {row.id} at line {line_number}")
        seen.add(row.id)
        rows.append(row)
    if not rows:
        raise ValueError(f"empty evaluation dataset: {path}")
    return rows


def dataset_fingerprint(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()
