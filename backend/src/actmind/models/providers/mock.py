import json
import re
from collections.abc import AsyncIterator
from typing import TypeVar
from uuid import uuid4

from pydantic import BaseModel

from actmind.models.llm import (
    LLMRequest,
    LLMResponse,
    ToolCall,
    ToolCallFunction,
    ToolCallingResponse,
    ToolDefinition,
)


T = TypeVar("T", bound=BaseModel)


class MockLLMProvider:
    name = "mock"

    async def complete(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(content=self._answer(request), model="mock")

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        answer = self._answer(request)
        for index in range(0, len(answer), 8):
            yield answer[index : index + 8]

    async def structured_complete(
        self, request: LLMRequest, response_schema: type[T]
    ) -> T:
        query = request.messages[-1].content
        intent, agent = self._classify(query)
        payload = {
            "primary_intent": intent,
            "secondary_intents": [],
            "confidence": 0.78,
            "requires_clarification": intent == "通用问答.未知意图",
            "reason": "Mock模型根据关键词完成候选精排",
        }
        return response_schema.model_validate(payload)

    async def complete_with_tools(
        self, request: LLMRequest, tools: list[ToolDefinition]
    ) -> ToolCallingResponse:
        available = {item.function.name for item in tools}
        user_text = next(
            (
                message.content or ""
                for message in reversed(request.messages)
                if message.role == "user"
            ),
            "",
        )
        order_match = re.search(r"AM\d{8}", user_text, flags=re.IGNORECASE)
        called = [message.name for message in request.messages if message.role == "tool"]
        if not order_match:
            return ToolCallingResponse(content="请提供订单号", model="mock")

        order_id = order_match.group(0).upper()
        desired: list[str] = []
        if any(word in user_text for word in ("状态", "订单到哪", "订单怎么样")):
            desired.append("get_order_detail")
        if any(word in user_text for word in ("物流", "快递", "送到", "到货", "发货")):
            desired.append("get_logistics")
        if any(word in user_text for word in ("退款", "到账")):
            desired.append("get_refund_progress")
        if not desired:
            desired.append("get_order_detail")

        next_tool = next(
            (name for name in desired if name in available and name not in called), None
        )
        if not next_tool:
            return ToolCallingResponse(content="工具查询已经完成", model="mock")
        return ToolCallingResponse(
            model="mock",
            prompt_tokens=40,
            completion_tokens=12,
            tool_calls=[
                ToolCall(
                    id=f"call_{uuid4().hex}",
                    function=ToolCallFunction(
                        name=next_tool,
                        arguments=json.dumps({"order_id": order_id}, ensure_ascii=False),
                    ),
                )
            ],
        )

    @staticmethod
    def _classify(text: str) -> tuple[str, str]:
        if any(word in text for word in ("退款", "物流", "订单", "快递", "售后")):
            if "物流" in text or "快递" in text:
                return "订单售后.物流查询", "order_agent"
            if "退款" in text and any(word in text for word in ("进度", "到账", "还没")):
                return "订单售后.退款进度", "order_agent"
            return "订单售后.订单状态", "order_agent"
        if any(word in text for word in ("药", "布洛芬", "禁忌", "副作用")):
            if "禁忌" in text or "不能" in text:
                return "药品咨询.禁忌事项", "medicine_agent"
            if "副作用" in text or "不良" in text:
                return "药品咨询.不良反应", "medicine_agent"
            return "药品咨询.功效与适应症", "medicine_agent"
        return "通用问答.未知意图", "general_agent"

    @staticmethod
    def _answer(request: LLMRequest) -> str:
        system = request.messages[0].content if request.messages else ""
        query = next(
            (
                message.content or ""
                for message in reversed(request.messages)
                if message.role == "user"
            ),
            "",
        )
        if "药品咨询Agent" in system:
            return f"我已识别到你的药品咨询：{query}。当前M1尚未接入权威知识库，请以说明书并咨询医生或药师为准。"
        if "订单售后Agent" in system:
            tool_messages = [message for message in request.messages if message.role == "tool"]
            if not tool_messages:
                if not re.search(r"AM\d{8}", query, flags=re.IGNORECASE):
                    return "请提供需要查询的订单号，格式为AM加8位数字。"
                return "当前没有获得可靠的订单查询结果，请稍后重试。"
            details: list[str] = []
            for message in tool_messages:
                try:
                    observation = json.loads(message.content or "{}")
                except json.JSONDecodeError:
                    continue
                if not observation.get("success"):
                    details.append(str(observation.get("summary") or "查询失败"))
                    continue
                data = observation.get("data") or {}
                if message.name == "get_order_detail":
                    details.append(
                        f"订单{data.get('order_id')}当前状态为{data.get('order_status')}，商品为{data.get('product_name')}"
                    )
                elif message.name == "get_logistics":
                    details.append(
                        f"物流状态为{data.get('status')}，最新位置是{data.get('latest_location')}，预计{data.get('estimated_delivery')}送达"
                    )
                elif message.name == "get_refund_progress":
                    details.append(
                        f"退款状态为{data.get('status')}，预计在{data.get('expected_complete_at')}前处理完成"
                    )
            return "；".join(details) + "。"
        if "澄清" in system:
            return "我还不能确定你要咨询药品知识还是订单售后，请补充一下具体问题。"
        return f"你好，我是ActMind智能客服。你刚才说：{query}"


class MockEmbeddingProvider:
    name = "mock"

    def __init__(self, dimensions: int = 256):
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vectorize(text) for text in texts]

    def _vectorize(self, text: str) -> list[float]:
        import hashlib
        import math

        vector = [0.0] * self._dimensions
        normalized = "".join(text.lower().split())
        tokens = list(normalized) + [normalized[i : i + 2] for i in range(len(normalized) - 1)]
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimensions
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]
