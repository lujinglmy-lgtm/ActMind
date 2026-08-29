import re

from actmind.routing.models import IntentConfig, RouteCandidate, RouteResult


class PatternRouter:
    def __init__(self, intents: list[IntentConfig]):
        self.intents = intents

    def route(self, text: str) -> tuple[RouteResult | None, dict[str, float]]:
        weak_scores: dict[str, float] = {}
        for intent in self.intents:
            for pattern in intent.patterns:
                if re.search(pattern, text, flags=re.IGNORECASE):
                    if intent.strong_pattern:
                        candidate = RouteCandidate(
                            intent=intent.name, target_agent=intent.target_agent, score=1.0
                        )
                        return (
                            RouteResult(
                                primary_intent=intent.name,
                                target_agent=intent.target_agent,
                                confidence=1.0,
                                decision_source="pattern",
                                candidates=[candidate],
                                reason=f"命中强规则：{pattern}",
                            ),
                            weak_scores,
                        )
                    weak_scores[intent.name] = max(weak_scores.get(intent.name, 0), 0.05)
        return None, weak_scores

