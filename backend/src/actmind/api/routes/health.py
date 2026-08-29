from fastapi import APIRouter

from actmind.api.dependencies import AppContainer


router = APIRouter(tags=["健康检查"])


@router.get("/health")
async def health(container: AppContainer) -> dict:
    return {
        "status": "ok",
        "llm_provider": container.llm.name,
        "embedding_provider": container.embedding.name,
        "agents": container.agents.names,
        "tools": container.tools.names,
        "agent_loop": "ready",
        "router": "ready",
    }
