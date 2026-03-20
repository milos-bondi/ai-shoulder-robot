from dataclasses import dataclass, field
from collections.abc import Callable
from typing import Any


@dataclass
class RegisteredTool:
    name: str
    func: Callable[..., Any]
    description: str = ""
    parameters: dict[str, str] = field(default_factory=dict)
    examples: list[str] = field(default_factory=list)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' già registrato")
        self._tools[tool.name] = tool

    def register_function(
        self,
        name: str,
        func: Callable[..., Any],
        description: str = "",
        parameters: dict[str, str] | None = None,
        examples: list[str] | None = None,
    ) -> None:
        self.register(
            RegisteredTool(
                name=name,
                func=func,
                description=description,
                parameters=parameters or {},
                examples=examples or [],
            )
        )

    def get(self, name: str) -> RegisteredTool:
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' non trovato")
        return self._tools[name]

    def has(self, name: str) -> bool:
        return name in self._tools

    def list_names(self) -> list[str]:
        return list(self._tools.keys())

    def list_tools(self) -> list[RegisteredTool]:
        return list(self._tools.values())

    def get_openai_tools(self) -> list[dict[str, Any]]:
        openai_tools = []
        for tool in self._tools.values():
            properties = {}
            required = []
            for p_name, p_desc in tool.parameters.items():
                is_required = True
                if "None" in p_desc or "opzionale" in p_desc.lower():
                    is_required = False
                    
                param_type = "string"
                if p_desc.startswith("float"):
                    param_type = "number"
                elif p_desc.startswith("int"):
                    param_type = "integer"
                elif p_desc.startswith("bool"):
                    param_type = "boolean"
                elif p_desc.startswith("list"):
                    param_type = "array"
                
                properties[p_name] = {
                    "type": param_type,
                    "description": p_desc.split("-", 1)[-1].strip() if "-" in p_desc else p_desc
                }
                if is_required:
                    required.append(p_name)
                    
            function_def = {
                "name": tool.name,
                "description": tool.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
                
            openai_tools.append({
                "type": "function",
                "function": function_def
            })
        return openai_tools


GLOBAL_TOOL_REGISTRY = ToolRegistry()