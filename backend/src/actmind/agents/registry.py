from actmind.agents.base import AgentConfig, BaseAgent
from actmind.agents.general import GeneralAgent
from actmind.agents.medicine import MedicineAgent
from actmind.agents.order import OrderAgent
from actmind.agent_loop.loop import AgentLoop
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.models.llm import LLMProvider


AGENT_TYPES: dict[str, type[BaseAgent]] = {
    "general_agent": GeneralAgent,
    "medicine_agent": MedicineAgent,
    "order_agent": OrderAgent,
}


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        if agent.name in self._agents:
            raise ValueError(f"Agent名称重复：{agent.name}")
        self._agents[agent.name] = agent

    def get(self, name: str) -> BaseAgent:
        agent = self._agents.get(name)
        if not agent:
            raise AppError(ErrorCode.AGENT_NOT_FOUND, f"Agent未注册：{name}", 500)
        return agent

    @property
    def names(self) -> list[str]:
        return list(self._agents)


def build_agent_registry(
    configs: list[AgentConfig],
    llm: LLMProvider,
    agent_loop: AgentLoop | None = None,
) -> AgentRegistry:
    registry = AgentRegistry()
    for config in configs:
        agent_type = AGENT_TYPES.get(config.name, BaseAgent)
        registry.register(agent_type(config, llm, agent_loop))
    return registry
