from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="User prompt for the ADK multi-agent system")
    session_id: str | None = Field(default=None, description="Optional session ID for multi-turn continuity")
    user_id: str = Field(default="default_user", min_length=1, description="User identifier")


class AskResponse(BaseModel):
    session_id: str
    user_id: str
    agent: str
    response: str
    tools_called: list[str]
    context: dict[str, Any]
