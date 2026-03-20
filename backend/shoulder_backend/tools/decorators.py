from .registry import GLOBAL_TOOL_REGISTRY


def tool(
    name: str | None = None,
    description: str = "",
    parameters: dict[str, str] | None = None,
    examples: list[str] | None = None,
):
    def decorator(func):
        tool_name = name or func.__name__
        GLOBAL_TOOL_REGISTRY.register_function(
            name=tool_name,
            func=func,
            description=description,
            parameters=parameters,
            examples=examples,
        )
        return func

    return decorator