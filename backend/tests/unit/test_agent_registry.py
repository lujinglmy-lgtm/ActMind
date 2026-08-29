import pytest

from actmind.agents.base import AgentConfig
from actmind.agents.registry import build_agent_registry
from actmind.core.exceptions import AppError
from actmind.models.providers.mock import MockLLMProvider


def test_registry_returns_registered_agent() -> None:
    registry = build_agent_registry(
        [
            AgentConfig(
                name="general_agent",
                display_name="通用",
                supported_intents=["通用问答.问候"],
                system_prompt="test",
            )
        ],
        MockLLMProvider(),
    )
    assert registry.get("general_agent").display_name == "通用"


def test_registry_rejects_unknown_agent() -> None:
    registry = build_agent_registry([], MockLLMProvider())
    with pytest.raises(AppError):
        registry.get("missing")

