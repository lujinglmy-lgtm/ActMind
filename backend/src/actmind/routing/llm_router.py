from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.models.llm import ChatMessage, LLMProvider, LLMRequest
from actmind.routing.models import LLMRouteDecision, RouteCandidate


class LLMRouter:
    def __init__(
        self,
        provider: LLMProvider,
        descriptions: dict[str, str],
        *,
        fallback_intent: str = "通用问答.未知意图",
        repair_retries: int = 0,
    ):
        self.provider = provider
        self.descriptions = descriptions
        self.fallback_intent = fallback_intent
        self.repair_retries = repair_retries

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
            "若请求超出药品咨询、订单售后和普通对话范围，或诉求含糊无法判断，"
            "必须选择通用问答.未知意图并将requires_clarification设为true，"
            "不得为了完成分类而猜测最接近的专业意图。"
            "订单售后只指本系统电商商品订单；外卖、航班、酒店等第三方订单属于未知意图。"
            "多意图请求以用户首先提出或最主要的诉求为primary_intent，"
            "其余明确诉求放入secondary_intents。"
            "返回JSON，字段为primary_intent、secondary_intents、confidence、"
            "requires_clarification、reason。"
        )
        request = LLMRequest(
            temperature=0,
            messages=[
                ChatMessage(
                    role="system",
                    content=(
                        "你是严格的客服意图分类器，不回答用户问题，只输出合法JSON。"
                        "分类依据是意图语义边界和对话上下文，不得把范围外请求硬归入业务意图。"
                    ),
                ),
                ChatMessage(role="user", content=prompt),
            ],
        )
        for attempt in range(self.repair_retries + 1):
            try:
                decision = await self.provider.structured_complete(request, LLMRouteDecision)
                break
            except AppError as exc:
                if exc.code != ErrorCode.LLM_INVALID_RESPONSE or attempt >= self.repair_retries:
                    raise
                request.messages[0].content += (
                    " 上一次输出格式无效。本次必须只返回符合字段约束的JSON对象。"
                )
        if decision.primary_intent not in allowed:
            decision.primary_intent = candidates[0].intent
            decision.confidence = 0
            decision.requires_clarification = True
            decision.reason = "模型选择了候选范围外意图，已进入兜底"
        decision.secondary_intents = [
            item for item in decision.secondary_intents if item in allowed
        ]
        if decision.primary_intent == self.fallback_intent:
            decision.requires_clarification = True
        return decision
