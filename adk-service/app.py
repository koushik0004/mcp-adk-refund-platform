from contextlib import asynccontextmanager
from dataclasses import dataclass, field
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
ACTIVE_CONTEXT_TOKEN_CAP = 4000
GENERAL_ASSISTANT_MAX_OUTPUT_TOKENS = 1000

def _estimate_tokens(text: str) -> int:
    """Lightweight token estimator (~4 chars per token) for context budget tracking."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)

@dataclass
class BoundedContextState:
    """Manages offloaded artifacts, rolling summary, and recent window under a 4k cap."""

    rolling_summary: str = ""
    offloaded_items: dict[str, str] = field(default_factory=dict)
    recent_turns: list[dict[str, str]] = field(default_factory=list)

    def _current_tokens(self) -> int:
        summary_tokens = _estimate_tokens(self.rolling_summary)
        turns_tokens = sum(
            _estimate_tokens(t.get("role", "")) + _estimate_tokens(t.get("content", ""))
            for t in self.recent_turns
        )
        return summary_tokens + turns_tokens

    def record_turn(self, role: str, content: str, max_tokens: int = ACTIVE_CONTEXT_TOKEN_CAP) -> None:
        cleaned = content.strip()
        if not cleaned:
            return

        # 1. Context offloading: move oversized single entries to an external store with a stub.
        if _estimate_tokens(cleaned) > 600:
            ref_id = f"offload_{len(self.offloaded_items) + 1}"
            self.offloaded_items[ref_id] = cleaned
            cleaned = f"[Offloaded {ref_id} ({_estimate_tokens(cleaned)} est. tokens): {cleaned[:180]}...]"

        self.recent_turns.append({"role": role, "content": cleaned})
        self._compact_to_budget(max_tokens=max_tokens)

    def _compact_to_budget(self, max_tokens: int) -> None:
        # 2. Rolling summarization + window compaction when active context exceeds budget.
        while self._current_tokens() > max_tokens and len(self.recent_turns) > 2:
            evicted = self.recent_turns.pop(0)
            snippet = f"{evicted['role']}: {evicted['content'][:160]}"
            if self.rolling_summary:
                combined = f"{self.rolling_summary} | {snippet}"
            else:
                combined = snippet

            # Cap rolling summary itself so it never crowds the active window.
            if _estimate_tokens(combined) > 900:
                combined = combined[-3200:]

            self.rolling_summary = combined

        # Hard guard if even rolling_summary + latest turn exceeds budget.
        while self._current_tokens() > max_tokens and self.rolling_summary:
            self.rolling_summary = self.rolling_summary[len(self.rolling_summary) // 2 :].lstrip(" |;")

    def build_bounded_prompt(self, user_prompt: str) -> str:
        sections: list[str] = []
        if self.rolling_summary:
            sections.append(f"[Conversation Summary]\n{self.rolling_summary}")
        if self.offloaded_items:
            keys = ", ".join(sorted(self.offloaded_items.keys())[-5:])
            sections.append(f"[Offloaded Context Keys Available]: {keys}")
        if self.recent_turns:
            history_lines = [f"{t['role'].upper()}: {t['content']}" for t in self.recent_turns[-6:]]
            sections.append("[Recent Turns]\n" + "\n".join(history_lines))

        sections.append(f"[Current User Request]\n{user_prompt}")
        return "\n\n".join(sections)

class ContextManager:
    """Per-session bounded context manager enforcing a 4k active context cap."""

    def __init__(self, active_token_cap: int = ACTIVE_CONTEXT_TOKEN_CAP) -> None:
        self.active_token_cap = active_token_cap
        self._sessions: dict[str, BoundedContextState] = {}

    def get_or_create(self, session_id: str) -> BoundedContextState:
        if session_id not in self._sessions:
            self._sessions[session_id] = BoundedContextState()
        return self._sessions[session_id]

    def prepare_prompt(self, session_id: str, user_prompt: str) -> str:
        state = self.get_or_create(session_id)
        bounded = state.build_bounded_prompt(user_prompt)
        state.record_turn("user", user_prompt, max_tokens=self.active_token_cap)
        return bounded

    def record_response(self, session_id: str, assistant_reply: str) -> dict[str, Any]:
        state = self.get_or_create(session_id)
        state.record_turn("assistant", assistant_reply, max_tokens=self.active_token_cap)
        return {
            "estimated_active_tokens": state._current_tokens(),
            "active_token_cap": self.active_token_cap,
            "offloaded_count": len(state.offloaded_items),
            "has_rolling_summary": bool(state.rolling_summary),
        }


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
    general_assistant = LlmAgent(
        name="general_assistant",
        model=model,
        description="Handles general Q&A, study explanations, and multi-turn conversation concisely.",
        instruction=(
            "You are a helpful general assistant. Answer clearly, concisely, and stay well within "
            "your response budget."
        ),
        generate_content_config=types.GenerateContentConfig(
            max_output_tokens=GENERAL_ASSISTANT_MAX_OUTPUT_TOKENS,
        ),
    )
    coordinator = LlmAgent(
        name="happy_math_coordinator",
        model=model,
        description="Routes user requests across refund/enrollment specialist and location/weather specialist.",
        instruction=(
            "You are the coordinator for Happy Math. Route enrollment and refund questions to `refund_specialist`, "
            "current time or weather questions to `location_assistant`, and general questions or chat to "
            "`general_assistant`. You may also use available MCP tools directly if appropriate, then return a "
            "clear, concise answer."
        ),
        sub_agents=[refund_agent, location_agent, general_assistant],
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
    context: dict[str, Any]

@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    if OPENROUTER_MODEL.startswith("openrouter/") and not os.getenv("OPENROUTER_API_KEY"):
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
    fastapi_app.state.context_manager = ContextManager(active_token_cap=ACTIVE_CONTEXT_TOKEN_CAP)

    try:
        yield
    finally:
        await toolset.close()

app = FastAPI(title="Happy Math ADK Service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    active_model = OPENROUTER_MODEL if OPENROUTER_MODEL.startswith("openrouter/") else GEMINI_MODEL
    return {
        "status": "ok",
        "service": "adk_service",
        "mcp_server_url": MCP_SERVER_URL,
        "model": active_model,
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

    context_manager: ContextManager = app.state.context_manager
    bounded_prompt = context_manager.prepare_prompt(session_id=session_id, user_prompt=payload.prompt)
    content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=bounded_prompt)],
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

    context_stats = context_manager.record_response(session_id=session_id, assistant_reply=response_text)
    return AskResponse(
        session_id=session_id,
        user_id=payload.user_id,
        agent=last_author,
        response=response_text,
        tools_called=tools_called,
        context=context_stats,
    )