"""Adapter to integrate unified BashTool into BaseTool-style runtimes."""

from __future__ import annotations

from typing import Any, Callable

from bash_tool.tool import BashTool


class BashBaseToolAdapter:
    """Expose unified BashTool with the same surface as BaseTool."""

    cacheable: bool = False
    timeout_seconds: int = 30

    def __init__(
        self,
        bash_tool: BashTool,
        result_builder: Callable[[Any, dict[str, Any]], Any] | None = None,
    ) -> None:
        self._bash_tool = bash_tool
        self._result_builder = result_builder or (lambda _context, payload: payload)
        self.name = self.get_name()
        self.description = self.get_description()

    def get_name(self) -> str:
        return self._bash_tool.get_name()

    def get_description(self) -> str:
        return self._bash_tool.get_description()

    def get_parameters(self) -> dict[str, Any]:
        return self._bash_tool.get_parameters()

    def is_concurrency_safe(self) -> bool:
        return self._bash_tool.is_concurrency_safe()

    def get_definition(self) -> dict[str, Any]:
        return {
            "name": self.get_name(),
            "description": self.get_description(),
            "parameters": self.get_parameters(),
            "is_concurrency_safe": self.is_concurrency_safe(),
            "timeout_seconds": self.timeout_seconds or 30,
            "cacheable": self.cacheable,
        }

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.get_name(),
                "description": self.get_description(),
                "parameters": self.get_parameters(),
            },
        }

    async def execute(
        self,
        parameters: dict[str, Any],
        context: Any,
        abort_signal: Any | None = None,
    ) -> Any:
        """Execute and convert the payload into runtime-specific ToolResult."""
        payload = await self._bash_tool.execute(
            parameters,
            context=context,
            abort_signal=abort_signal,
        )
        return self._result_builder(context, payload)
