# Project Map

## Directory Structure

```text
mcp-adk-refund-platform/
├── pyproject.toml                  # Root uv workspace configuration
├── uv.lock                         # Locked dependency graph
├── Makefile                        # Build, smoke-check, DB setup, and run targets
├── happy_math_subscription.db      # SQLite database (at repo root)
├── api-service/                    # FastAPI + SQLite subscription & refund API
│   ├── pyproject.toml
│   ├── main.py                     # FastAPI app & endpoints
│   └── setup_database.py           # SQLite schema & seed script
├── mcp-service/                    # FastMCP server exposing API & Tavily tools
│   ├── pyproject.toml
│   └── server.py                   # FastMCP app & tool definitions
├── adk-service/                    # Google ADK multi-agent service & ADK Web wrapper
│   ├── pyproject.toml
│   ├── app.py                      # FastAPI (/health, /ask) + ADK Runner & agents
│   └── adk_web_agents/
│       ├── __init__.py
│       └── happy_math_agent/
│           ├── __init__.py
│           └── agent.py            # ADK Web UI agent loader
├── frontend/                       # Frontend workspace member (placeholder)
│   └── pyproject.toml
└── docs/
    └── project-artifacts/          # Lifecycle documentation
```

## Entry Points

| Component | Entry Point | Run Command |
| :--- | :--- | :--- |
| `api-service` | `api-service/main.py` (`app`) | `make run-api` |
| `mcp-service` | `mcp-service/server.py` (`app` / `mcp`) | `make run-mcp` |
| `adk-service` (API) | `adk-service/app.py` (`app`) | `make run-adk-api` |
| `adk-service` (Web) | `adk-service/adk_web_agents/happy_math_agent/agent.py` (`root_agent`) | `make run-adk-web` |
| DB Setup | `api-service/setup_database.py` | `make setup-db` |

## Directory Responsibilities

- **`api-service/`**: Owns SQLite persistence (`happy_math_subscription.db`) and REST endpoints for enrollments and refund requests.
- **`mcp-service/`**: Exposes FastMCP tools that proxy `api-service` over HTTP (`httpx`) and query Tavily (`tavily-python`) + `zoneinfo.ZoneInfo` for location time/weather.
- **`adk-service/`**: Hosts the Google ADK multi-agent system (`happy_math_coordinator`, `refund_specialist`, `location_assistant`) using `MCPToolset` (`StreamableHTTPConnectionParams`) and `LiteLlm` / Gemini models.
- **`frontend/`**: Currently contains only `pyproject.toml` (no UI source files yet).
