from types import SimpleNamespace

from actmind.models.providers.aliyun_embedding import AliyunEmbeddingProvider


class FakeEmbeddings:
    def __init__(self) -> None:
        self.batch_sizes: list[int] = []

    async def create(self, *, model: str, input: list[str], dimensions: int):
        self.batch_sizes.append(len(input))
        return SimpleNamespace(
            data=[SimpleNamespace(index=index, embedding=[float(index), 1.0]) for index in range(len(input))]
        )


class FakeClient:
    def __init__(self) -> None:
        self.embeddings = FakeEmbeddings()


async def test_embedding_requests_are_split_into_provider_batches() -> None:
    provider = AliyunEmbeddingProvider(
        api_key="test", base_url="https://example.test", model="test", dimensions=2, timeout=1
    )
    fake_client = FakeClient()
    provider.client = fake_client
    result = await provider.embed([f"text-{index}" for index in range(23)])
    assert fake_client.embeddings.batch_sizes == [10, 10, 3]
    assert len(result) == 23

