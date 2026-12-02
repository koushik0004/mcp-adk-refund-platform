from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool import MCPToolset, StreamableHTTPConnectionParams
from google.genai import types
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv()

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:3011/mcp")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/google/gemini-2.5-flash-lite")
APP_NAME = os.getenv("APP_NAME", "happy_math_adk_service")

def _resolve_model(model_name: str) -> Any:
    if model_name.startswith("openrouter/"):
        from google.adk.models.lite_llm import LiteLlm

        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is required when OPENROUTER_MODEL starts with 'openrouter/'")
        return LiteLlm(model=model_name, api_key=api_key)
    return model_name

def build_multi_agent_system(mcp_toolset: MCPToolset) -> LlmAgent:
    model = _resolve_model(OPENROUTER_MODEL)

    refund_agent = LlmAgent(
        name="refund_specialist",
        model=model,
        description="Handles Happy Math course enrollment lookups, refund eligibility checks (7-day / 20% completion rules), and refund requests.",
        instruction=(
            "You are the refund and enrollment specialist for Happy Math. "
            "Use the MCP enrollment and refund tools to inspect enrollments, check refund status/eligibility, "
            "and submit refund requests when asked. Be clear, accurate, and grounded in tool outputs."
        ),
        tools=[mcp_toolset],
    )

    location_agent = LlmAgent(
        name="location_assistant",
        model=model,
        description="Handles current local date/time and live weather queries for a given location.",
        instruction=(
            "You are a location assistant. Use the location time and weather MCP tool whenever a user asks "
            "for current local time, timezone, or live weather for a place."
        ),
        tools=[mcp_toolset],
    )
    coordinator = LlmAgent(
        name="happy_math_coordinator",
        model=model,
        description="Routes user requests across refund/enrollment specialist and location/weather specialist.",
        instruction=(
            "You are the coordinator for Happy Math. Route enrollment and refund questions to `refund_specialist`, "
            "and current time or weather questions to `location_assistant`. You may also use available MCP tools "
            "directly if appropriate, then return a clear, concise answer."
        ),
        sub_agents=[refund_agent, location_agent],
        tools=[mcp_toolset],
    )
    return coordinator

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

@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    if not OPENROUTER_MODEL.startswith("openrouter/") and not os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("OPENROUTER_API_KEY is not set in environment or .env")

    toolset = MCPToolset(
        connection_params=StreamableHTTPConnectionParams(url=MCP_SERVER_URL)
    )
    root_agent = build_multi_agent_system(toolset)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )

    fastapi_app.state.toolset = toolset
    fastapi_app.state.root_agent = root_agent
    fastapi_app.state.session_service = session_service
    fastapi_app.state.runner = runner

    try:
        yield
    finally:
        await toolset.close()

app = FastAPI(title="Happy Math ADK Service", lifespan=lifespan)

@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "adk_service",
        "mcp_server_url": MCP_SERVER_URL,
        "model": GEMINI_MODEL,
    }

@app.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest) -> AskResponse:
    runner: Runner = app.state.runner
    session_service: InMemorySessionService = app.state.session_service

    session_id = payload.session_id or str(uuid4())
    existing_session = await session_service.get_session(
        app_name=APP_NAME,
        user_id=payload.user_id,
        session_id=session_id,
    )
    if existing_session is None:
        await session_service.create_session(
            app_name=APP_NAME,
            user_id=payload.user_id,
            session_id=session_id,
        )

    content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=payload.prompt)],
    )
    final_text_parts: list[str] = []
    tools_called: list[str] = []
    last_author: str = app.state.root_agent.name

    try:
        async for event in runner.run_async(
            user_id=payload.user_id,
            session_id=session_id,
            new_message=content,
        ):
            if getattr(event, "author", None):
                last_author = event.author

            function_calls = event.get_function_calls() if hasattr(event, "get_function_calls") else []
            for fc in function_calls or []:
                if getattr(fc, "name", None):
                    tools_called.append(fc.name)

            if event.is_final_response() and event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "text", None):
                        final_text_parts.append(part.text)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"ADK execution failed: {exc}") from exc

    response_text = "\n".join(final_text_parts).strip()
    if not response_text:
        response_text = "No text response was generated."

    return AskResponse(
        session_id=session_id,
        user_id=payload.user_id,
        agent=last_author,
        response=response_text,
        tools_called=tools_called,
    )