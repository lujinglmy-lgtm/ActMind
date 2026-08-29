from actmind.core.config import Settings
from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.models.embedding import EmbeddingProvider
from actmind.models.llm import LLMProvider
from actmind.models.providers.aliyun_embedding import AliyunEmbeddingProvider
from actmind.models.providers.deepseek import DeepSeekProvider
from actmind.models.providers.mock import MockEmbeddingProvider, MockLLMProvider
from actmind.models.providers.qwen import QwenProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        return MockLLMProvider()
    if settings.llm_provider == "deepseek":
        if not settings.deepseek_api_key:
            raise AppError(ErrorCode.LLM_UNAVAILABLE, "缺少DEEPSEEK_API_KEY")
        return DeepSeekProvider(
            name="deepseek",
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    if not (settings.qwen_api_key or settings.dashscope_api_key):
        raise AppError(ErrorCode.LLM_UNAVAILABLE, "缺少QWEN_API_KEY或DASHSCOPE_API_KEY")
    return QwenProvider(
        name="qwen",
        api_key=settings.qwen_api_key or settings.dashscope_api_key or "",
        base_url=settings.qwen_base_url,
        model=settings.qwen_model,
        timeout=settings.llm_timeout_seconds,
    )


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "mock":
        return MockEmbeddingProvider(min(settings.embedding_dimensions, 256))
    if not settings.dashscope_api_key:
        raise AppError(ErrorCode.EMBEDDING_UNAVAILABLE, "缺少DASHSCOPE_API_KEY")
    return AliyunEmbeddingProvider(
        api_key=settings.dashscope_api_key,
        base_url=settings.aliyun_embedding_base_url,
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        timeout=settings.llm_timeout_seconds,
    )

