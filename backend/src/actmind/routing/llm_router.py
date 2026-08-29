from actmind.models.llm import ChatMessage, LLMProvider, LLMRequest
from actmind.routing.models import LLMRouteDecision, RouteCandidate


class LLMRouter:
    def __init__(self, provider: LLMProvider, descriptions: dict[str, str]):
        self.provider = provider
        self.descriptions = descriptions

    async def rank(
        self, text: str, recent_messages: list[dict[str, str]], candidates: list[RouteCandidate]
    ) -> LLMRouteDecision:
        candidate_text = "\n".join(
            f"- {item.intent}: {self.descriptions[item.intent]}" for item in candidates
        )
        history = "\n".join(
            f"{message['role']}: {message['content']}" for message in recent_messages[-4:]
        )
        allowed = [item.intent for item in candidates]
        prompt = (
            f"候选意图：\n{candidate_text}\n\n最近对话：\n{history}\n\n"
            f"用户最新输入：{text}\n\n"
            f"只能从以下意图中选择：{allowed}。"
            "返回JSON，字段为primary_intent、secondary_intents、confidence、"
            "requires_clarification、reason。"
        )
        request = LLMRequest(
            temperature=0,
            messages=[
                ChatMessage(
                    role="system",
                    content="你是客服意图分类器，不回答用户问题，只输出合法JSON。",
                ),
                ChatMessage(role="user", content=prompt),
            ],
        )
        decision = await self.provider.structured_complete(request, LLMRouteDecision)
        if decision.primary_intent not in allowed:
            decision.primary_intent = candidates[0].intent
            decision.confidence = 0
            decision.requires_clarification = True
            decision.reason = "模型选择了候选范围外意图，已进入兜底"
        decision.secondary_intents = [
            item for item in decision.secondary_intents if item in allowed
        ]
        return decision

