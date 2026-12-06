import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv()

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:3011/mcp")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/google/gemini-2.5-flash-lite")
APP_NAME = os.getenv("APP_NAME", "happy_math_adk_service")
ACTIVE_CONTEXT_TOKEN_CAP = int(os.getenv("ACTIVE_CONTEXT_TOKEN_CAP", "4000"))
GENERAL_ASSISTANT_MAX_OUTPUT_TOKENS = int(os.getenv("GENERAL_ASSISTANT_MAX_OUTPUT_TOKENS", "1000"))
