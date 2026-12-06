import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import MCPToolset
from google.genai import types

from config import GENERAL_ASSISTANT_MAX_OUTPUT_TOKENS, OPENROUTER_MODEL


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
