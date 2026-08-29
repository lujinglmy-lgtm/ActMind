import math

from actmind.models.embedding import EmbeddingProvider
from actmind.routing.models import IntentConfig, RouteCandidate


def cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left)) or 1.0
    right_norm = math.sqrt(sum(value * value for value in right)) or 1.0
    return dot / (left_norm * right_norm)


class EmbeddingRouter:
    def __init__(self, provider: EmbeddingProvider, intents: list[IntentConfig]):
        self.provider = provider
        self.intents = intents
        self._example_vectors: dict[str, list[list[float]]] = {}

    async def initialize(self) -> None:
        examples = [example for intent in self.intents for example in intent.examples]
        vectors = await self.provider.embed(examples)
        cursor = 0
        for intent in self.intents:
            size = len(intent.examples)
            self._example_vectors[intent.name] = vectors[cursor : cursor + size]
            cursor += size

    async def candidates(
        self,
        text: str,
        weak_scores: dict[str, float],
        top_k: int,
        required_intents: set[str] | None = None,
    ) -> list[RouteCandidate]:
        query_vector = (await self.provider.embed([text]))[0]
        results: list[RouteCandidate] = []
        for intent in self.intents:
            scores = [
                cosine_similarity(query_vector, vector)
                for vector in self._example_vectors[intent.name]
            ]
            score = max(scores) + weak_scores.get(intent.name, 0)
            results.append(
                RouteCandidate(
                    intent=intent.name,
                    target_agent=intent.target_agent,
                    score=min(score, 1.0),
                )
            )
        ranked = sorted(results, key=lambda item: item.score, reverse=True)
        selected = ranked[:top_k]
        for required in required_intents or set():
            if any(item.intent == required for item in selected):
                continue
            candidate = next((item for item in ranked if item.intent == required), None)
            if candidate:
                selected[-1] = candidate
        return selected
