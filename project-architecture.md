# Project Architecture

## High-Level Architecture

`mcp-adk-refund-platform` is organized as three communicating Python services backed by SQLite and external APIs (Tavily, OpenRouter/Gemini):

```mermaid
flowchart LR
    User["User / Client"] -->|POST /ask| ADK["adk-service (FastAPI + Google ADK)"]
    User -->|ADK Web UI| ADKWeb["adk-service (adk web)"]
    ADK -->|Streamable HTTP /mcp| MCP["mcp-service (FastMCP)"]
    ADKWeb -->|Streamable HTTP /mcp| MCP
    MCP -->|httpx REST| API["api-service (FastAPI)"]
    API -->|sqlite3| DB[("happy_math_subscription.db")]
    MCP -->|TavilyClient| Tavily["Tavily Search API"]
    ADK -->|LiteLlm / GenAI| LLM["OpenRouter / Gemini LLM"]
```

## Component Responsibilities & Boundaries

1. **`api-service` (`api-service/main.py`)**:
   - Owns all SQLite reads and writes to `happy_math_subscription.db`.
   - Enforces foreign keys (`PRAGMA foreign_keys = ON`) and refund state transitions (`active` -> `refund_requested`).
2. **`mcp-service` (`mcp-service/server.py`)**:
   - Acts as the tool boundary for agents.
   - Proxies enrollment and refund operations to `REFUNDS_API_URL` via `httpx.AsyncClient`.
   - Resolves location timezones via Tavily + `zoneinfo.ZoneInfo` and fetches live weather via Tavily.
3. **`adk-service` (`adk-service/app.py`)**:
   - Manages multi-turn conversation state in `InMemorySessionService`.
   - Connects to `MCP_SERVER_URL` via `MCPToolset(StreamableHTTPConnectionParams(...))`.
   - Coordinates `happy_math_coordinator` -> `refund_specialist` / `location_assistant`.
4. **`frontend/`**:
   - Reserved workspace member; not yet implemented.
