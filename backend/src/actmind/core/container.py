from dataclasses import dataclass

from pydantic import BaseModel

from actmind.agents.base import AgentConfigFile
from actmind.agents.registry import AgentRegistry, build_agent_registry
from actmind.agent_loop.loop import AgentLoop
from actmind.agent_loop.models import AgentLoopSettings
from actmind.core.config import BACKEND_ROOT, Settings
from actmind.core.loaders import load_yaml
from actmind.models.embedding import EmbeddingProvider
from actmind.models.factory import create_embedding_provider, create_llm_provider
from actmind.models.llm import LLMProvider
from actmind.routing.cascaded_router import CascadedRouter
from actmind.routing.embedding_router import EmbeddingRouter
from actmind.routing.llm_router import LLMRouter
from actmind.routing.models import IntentConfigFile
from actmind.routing.pattern_router import PatternRouter
from actmind.tools.order.repository import MockOrderRepository
from actmind.tools.order.tools import (
    GetLogisticsTool,
    GetOrderDetailTool,
    GetRefundProgressTool,
)
from actmind.tools.registry import ToolRegistry


BACKEND_DATA_DIR = BACKEND_ROOT / "data"


class PatternSettings(BaseModel):
    enabled: bool = True


class EmbeddingSettings(BaseModel):
    top_k: int = 3
    direct_threshold: float = 0.82
    min_margin: float = 0.08


class LLMRoutingSettings(BaseModel):
    min_confidence: float = 0.65
    repair_retries: int = 1


class RoutingSettings(BaseModel):
    pattern: PatternSettings = PatternSettings()
    embedding: EmbeddingSettings = EmbeddingSettings()
    llm: LLMRoutingSettings = LLMRoutingSettings()
    fallback_agent: str = "general_agent"
    fallback_intent: str = "通用问答.未知意图"
    recent_message_limit: int = 8
    message_max_length: int = 4000


@dataclass
class Container:
    settings: Settings
    llm: LLMProvider
    embedding: EmbeddingProvider
    agents: AgentRegistry
    router: CascadedRouter
    routing_settings: RoutingSettings
    tools: ToolRegistry
    agent_loop_settings: AgentLoopSettings


async def build_container(settings: Settings) -> Container:
    agents_file = load_yaml(settings.config_dir / "agents.yaml", AgentConfigFile)
    intents_file = load_yaml(settings.config_dir / "intents.yaml", IntentConfigFile)
    routing = load_yaml(settings.config_dir / "routing.yaml", RoutingSettings)
    loop_settings = load_yaml(settings.config_dir / "agent_loop.yaml", AgentLoopSettings)

    llm = create_llm_provider(settings)
    embedding = create_embedding_provider(settings)
    order_repository = MockOrderRepository(BACKEND_DATA_DIR / "mock_orders.yaml")
    tools = ToolRegistry(loop_settings.tool_timeout_seconds)
    tools.register(GetOrderDetailTool(order_repository))
    tools.register(GetLogisticsTool(order_repository))
    tools.register(GetRefundProgressTool(order_repository))
    agent_loop = AgentLoop(llm, tools, loop_settings)
    agents = build_agent_registry(agents_file.agents, llm, agent_loop)

    for agent_config in agents_file.agents:
        tools.schemas(agent_config.tools)

    for intent in intents_file.intents:
        agent = agents.get(intent.target_agent)
        if intent.name not in agent.supported_intents:
            raise ValueError(f"意图{intent.name}未在Agent {agent.name}中声明")

    embedding_router = EmbeddingRouter(embedding, intents_file.intents)
    await embedding_router.initialize()
    descriptions = {item.name: item.description for item in intents_file.intents}
    router = CascadedRouter(
        pattern_router=PatternRouter(intents_file.intents),
        embedding_router=embedding_router,
        llm_router=LLMRouter(
            llm,
            descriptions,
            fallback_intent=routing.fallback_intent,
            repair_retries=routing.llm.repair_retries,
        ),
        top_k=routing.embedding.top_k,
        direct_threshold=routing.embedding.direct_threshold,
        min_margin=routing.embedding.min_margin,
        llm_min_confidence=routing.llm.min_confidence,
        fallback_agent=routing.fallback_agent,
        fallback_intent=routing.fallback_intent,
    )
    return Container(settings, llm, embedding, agents, router, routing, tools, loop_settings)
