from .registry import GLOBAL_TOOL_REGISTRY

# importa il modulo per attivare i decorator
from . import tools as _tools

# riesporta i tool principali
from .tools import (
    get_current_time,
    calculate,
    search_web,
    get_weather,
    describe_scene,
    explain_concept,
)

__all__ = [
    "GLOBAL_TOOL_REGISTRY",
    "get_current_time",
    "calculate",
    "search_web",
    "get_weather",
    "describe_scene",
    "explain_concept",
]