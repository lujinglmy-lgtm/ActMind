import asyncio
import json
import time
from typing import Any

from pydantic import ValidationError

from actmind.models.llm import ToolCall, ToolDefinition, ToolFunction
from actmind.tools.base import BaseTool, ToolContext, ToolExecution, ToolResult


class ToolRegistry:
    def __init__(self, default_timeout_seconds: float = 5) -> None:
        self._tools: dict[str, BaseTool] = {}
        self.default_timeout_seconds = default_timeout_seconds

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"工具名称重复：{tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self, names: list[str]) -> list[ToolDefinition]:
        definitions: list[ToolDefinition] = []
        for name in names:
            tool = self.get(name)
            if not tool:
                raise ValueError(f"Agent引用了未注册工具：{name}")
            definitions.append(
                ToolDefinition(
                    function=ToolFunction(
                        name=tool.name,
                        description=tool.description,
                        parameters=tool.args_model.model_json_schema(),
                    )
                )
            )
        return definitions

    @staticmethod
    def _error(
        tool_name: str,
        error_code: str,
        message: str,
        started: float,
        arguments: dict[str, Any] | None = None,
    ) -> ToolExecution:
        return ToolExecution(
            tool_name=tool_name,
            arguments=arguments or {},
            result=ToolResult(
                success=False,
                message=message,
                error_code=error_code,
            ),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    async def execute(
        self,
        call: ToolCall,
        context: ToolContext,
        allowed_names: list[str],
    ) -> ToolExecution:
        started = time.perf_counter()
        name = call.function.name
        if name not in allowed_names:
            return self._error(name, "TOOL_NOT_FOUND", "当前Agent无法使用该工具", started)
        tool = self.get(name)
        if not tool:
            return self._error(name, "TOOL_NOT_FOUND", "工具未注册", started)
        try:
            raw_arguments = json.loads(call.function.arguments)
            if not isinstance(raw_arguments, dict):
                raise ValueError("工具参数必须是JSON对象")
            arguments = tool.args_model.model_validate(raw_arguments)
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            return self._error(
                name,
                "TOOL_ARGUMENTS_INVALID",
                f"工具参数校验失败：{exc}",
                started,
            )

        timeout = tool.timeout_seconds or self.default_timeout_seconds
        try:
            async with asyncio.timeout(timeout):
                raw_result = await tool.execute(context, arguments)
            validated = tool.result_model.model_validate(raw_result)
            return ToolExecution(
                tool_name=name,
                arguments=arguments.model_dump(mode="json"),
                result=ToolResult(
                    success=True,
                    data=validated.model_dump(mode="json"),
                    message="工具执行成功",
                ),
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        except TimeoutError:
            return self._error(
                name,
                "TOOL_TIMEOUT",
                "工具执行超时",
                started,
                arguments.model_dump(mode="json"),
            )
        except LookupError as exc:
            code, _, message = str(exc).partition(":")
            return self._error(
                name,
                code or "TOOL_EXECUTION_FAILED",
                message or "业务数据不存在",
                started,
                arguments.model_dump(mode="json"),
            )
        except ValidationError:
            return self._error(
                name,
                "TOOL_RESULT_INVALID",
                "工具返回结果格式不正确",
                started,
                arguments.model_dump(mode="json"),
            )
        except Exception:
            return self._error(
                name,
                "TOOL_EXECUTION_FAILED",
                "工具执行失败",
                started,
                arguments.model_dump(mode="json"),
            )
