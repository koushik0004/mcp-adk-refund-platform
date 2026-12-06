from contextlib import asynccontextmanager
import os
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool import MCPToolset, StreamableHTTPConnectionParams
from google.genai import types

from agents import build_multi_agent_system
from config import (
    ACTIVE_CONTEXT_TOKEN_CAP,
    APP_NAME,
    GEMINI_MODEL,
    MCP_SERVER_URL,
    OPENROUTER_MODEL,
)
from context import ContextManager
from schemas import AskRequest, AskResponse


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
