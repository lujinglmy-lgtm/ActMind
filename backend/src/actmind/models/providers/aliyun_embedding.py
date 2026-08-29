from openai import AsyncOpenAI

from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError


class AliyunEmbeddingProvider:
    name = "aliyun"
    batch_size = 10

    def __init__(
        self, *, api_key: str, base_url: str, model: str, dimensions: int, timeout: float
    ) -> None:
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        self.model = model
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            vectors: list[list[float]] = []
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start : start + self.batch_size]
                response = await self.client.embeddings.create(
                    model=self.model, input=batch, dimensions=self._dimensions
                )
                ordered = sorted(response.data, key=lambda item: item.index)
                vectors.extend(item.embedding for item in ordered)
            return vectors
        except Exception as exc:
            raise AppError(
                ErrorCode.EMBEDDING_UNAVAILABLE, "向量模型服务暂时不可用", 503
            ) from exc
