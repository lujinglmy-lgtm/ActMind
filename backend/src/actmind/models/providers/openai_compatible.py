import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any, TypeVar

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from actmind.core.error_codes import ErrorCode
from actmind.core.exceptions import AppError
from actmind.models.llm import (
    LLMRequest,
    LLMResponse,
    ToolCall,
    ToolCallFunction,
    ToolCallingResponse,
    ToolDefinition,
)


T = TypeVar("T", bound=BaseModel)


class OpenAICompatibleProvider:
    def __init__(
        self, *, name: str, api_key: str, base_url: str, model: str, timeout: float
    ) -> None:
        self.name = name
        self.model = model
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout)

    @staticmethod
    def _messages(request: LLMRequest) -> list[dict[str, Any]]:
        return [message.model_dump(exclude_none=True) for message in request.messages]

    def _request_options(self, request: LLMRequest) -> dict[str, Any]:
        options: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": self._messages(request),
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            options["max_tokens"] = request.max_tokens
        return options

    def _translate_error(self, exc: Exception) -> AppError:
        if isinstance(exc, asyncio.TimeoutError):
            return AppError(ErrorCode.LLM_TIMEOUT, "模型响应超时，请稍后重试", 504)
        if isinstance(exc, RateLimitError):
            return AppError(ErrorCode.LLM_UNAVAILABLE, "模型服务繁忙，请稍后重试", 503)
        if isinstance(exc, (APIConnectionError, APIStatusError)):
            return AppError(ErrorCode.LLM_UNAVAILABLE, "模型服务暂时不可用", 503)
        return AppError(ErrorCode.LLM_UNAVAILABLE, "模型调用失败", 503)

    async def complete(self, request: LLMRequest) -> LLMResponse:
        try:
            response = await self.client.chat.completions.create(
                **self._request_options(request), stream=False
            )
            content = response.choices[0].message.content or ""
            usage = response.usage
            return LLMResponse(
                content=content,
                model=response.model,
                prompt_tokens=usage.prompt_tokens if usage else None,
                completion_tokens=usage.completion_tokens if usage else None,
            )
        except Exception as exc:
            raise self._translate_error(exc) from exc

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        try:
            stream = await self.client.chat.completions.create(
                **self._request_options(request), stream=True
            )
            async for chunk in stream:
                text = chunk.choices[0].delta.content if chunk.choices else None
                if text:
                    yield text
        except Exception as exc:
            raise self._translate_error(exc) from exc

    async def structured_complete(
        self, request: LLMRequest, response_schema: type[T]
    ) -> T:
        try:
            options = self._request_options(request)
            options["temperature"] = 0
            response = await self.client.chat.completions.create(
                **options, response_format={"type": "json_object"}, stream=False
            )
            content = response.choices[0].message.content or "{}"
            return response_schema.model_validate(json.loads(content))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise AppError(ErrorCode.LLM_INVALID_RESPONSE, "模型返回格式不正确", 502) from exc
        except Exception as exc:
            if isinstance(exc, AppError):
                raise
            raise self._translate_error(exc) from exc

    async def complete_with_tools(
        self, request: LLMRequest, tools: list[ToolDefinition]
    ) -> ToolCallingResponse:
        try:
            response = await self.client.chat.completions.create(
                **self._request_options(request),
                tools=[item.model_dump() for item in tools],
                tool_choice="auto",
                stream=False,
            )
            message = response.choices[0].message
            calls = [
                ToolCall(
                    id=item.id,
                    function=ToolCallFunction(
                        name=item.function.name,
                        arguments=item.function.arguments,
                    ),
                )
                for item in (message.tool_calls or [])
            ]
            usage = response.usage
            return ToolCallingResponse(
                content=message.content,
                tool_calls=calls,
                model=response.model,
                prompt_tokens=usage.prompt_tokens if usage else None,
                completion_tokens=usage.completion_tokens if usage else None,
            )
        except Exception as exc:
            raise self._translate_error(exc) from exc
