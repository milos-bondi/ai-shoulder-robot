# shoulder_backend/tools/tool_types.py

from typing import Any
from pydantic import BaseModel, Field


class RawToolOutput(BaseModel):
    tool: str
    success: bool = True
    data: dict[str, Any] = Field(default_factory=dict)
    voice_lines: list[str] = Field(default_factory=list)
    error: str | None = None