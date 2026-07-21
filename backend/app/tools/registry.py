"""Global tool registry. Plugins register additional tools here at runtime."""
from __future__ import annotations

from typing import Dict, List

from app.core.logging_layer import logger
from app.tools.base import Tool
from app.tools.builtin import BUILTIN_TOOLS


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}
        for t in BUILTIN_TOOLS:
            self.register(t)

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool
        logger.log("tool", f"REGISTER {tool.name}", data={"description": tool.description})

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def all(self) -> List[Tool]:
        return list(self._tools.values())

    def describe(self) -> str:
        return "\n".join(f"- {t.name}: {t.description}" for t in self._tools.values())

    def as_list(self) -> List[dict]:
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]


registry = ToolRegistry()
