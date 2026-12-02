# mcp-adk-refund-platform

A multi-service Python (`>=3.13`, `uv` workspace) platform for **Happy Math** course enrollment lookups, refund request handling, and live location/weather queries—built with **FastAPI**, **FastMCP**, and **Google ADK**.

---

## Project Structure & Folder Responsibilities

```text
mcp-adk-refund-platform/
├── pyproject.toml                  # Root uv workspace configuration
├── uv.lock                         # Locked dependency graph
├── Makefile                        # Build, smoke-check, DB setup, and run targets
├── happy_math_subscription.db      # SQLite database (initialized at repo root)
├── api-service/                    # FastAPI + SQLite subscription & refund API
│   ├── .env.example                # Environment template for api-service
│   ├── pyproject.toml
│   ├── main.py                     # REST API (/enrollments, /request-refund, /status)
│   └── setup_database.py           # SQLite schema & seed data script
├── mcp-service/                    # FastMCP server exposing API & Tavily tools
│   ├── .env.example                # Environment template for mcp-service
│   ├── pyproject.toml
│   └── server.py                   # FastMCP server & @mcp.tool definitions
├── adk-service/                    # Google ADK multi-agent service & ADK Web UI
│   ├── .env.example                # Environment template for adk-service
│   ├── pyproject.toml
│   ├── app.py                      # FastAPI (/health, /ask) + ADK Runner & agents
│   └── adk_web_agents/
│       └── happy_math_agent/
│           └── agent.py            # ADK Web UI loader (exposes root_agent)
├── frontend/                       # Reserved workspace member (placeholder only)
│   └── pyproject.toml
└── docs/
    └── project-artifacts/          # Project lifecycle & context documentation
```

### How Each Service Is Planned

| Service | Responsibility |
| :--- | :--- |
| **`api-service`** | Owns SQLite persistence (`happy_math_subscription.db`) with foreign keys enabled. Exposes REST endpoints to list/get enrollments, submit refund requests (`active` → `refund_requested`), and update enrollment status. |
| **`mcp-service`** | Acts as the tool boundary for AI agents using `FastMCP`. Proxies enrollment/refund operations to `api-service` over HTTP (`httpx`) and provides Tavily-backed location date/time (`ZoneInfo`) and live weather tools. |
| **`adk-service`** | Hosts the Google ADK multi-agent system (`happy_math_coordinator`, `refund_specialist`, `location_assistant`) connected to `mcp-service` via Streamable HTTP (`/mcp`). Exposes both a REST API (`/ask`, `/health`) and the interactive ADK Web UI. |
| **`frontend`** | Placeholder `uv` workspace member (`frontend/pyproject.toml`) reserved for a future client UI. |

---

## Environment Setup (`.env.example`)

`.env` files are **not committed** to version control. Before running any service, copy the `.env.example` template in each service directory to `.env` and fill in your local values (ports and API keys such as `TAVILY_API_KEY` and `OPENROUTER_API_KEY`):

```bash
cp api-service/.env.example api-service/.env
cp mcp-service/.env.example mcp-service/.env
cp adk-service/.env.example adk-service/.env
```

---

## Prerequisites & Installation

1. **Python `>=3.13`** and **`uv`** installed.
2. Sync all workspace packages:
   ```bash
   make sync
   ```
3. (Optional) Verify package imports across all services:
   ```bash
   make check
   ```
4. Initialize the SQLite database (`happy_math_subscription.db`):
   ```bash
   make setup-db
   ```

---

## How to Run the Application

### Option 1: Run Everything Together

Start `api-service`, `mcp-service`, `adk-service` (API), and `adk-service` (ADK Web UI) in sequence:

```bash
make run-all
```

### Option 2: Run Services Individually

Start each service in its own terminal in this order:

1. **API Service** (`api-service/main.py`):
   ```bash
   make run-api
   ```
2. **MCP Service** (`mcp-service/server.py`):
   ```bash
   make run-mcp
   ```
3. **ADK API Service** (`adk-service/app.py`):
   ```bash
   make run-adk-api
   ```
4. **ADK Web UI** (`adk-service/adk_web_agents/happy_math_agent/agent.py`):
   ```bash
   make run-adk-web
   ```

---

## Visualizing & Testing the Expected Output

1. **ADK Web UI (Interactive Chat & Agent Trace)**
   - Once `make run-adk-web` (or `make run-all`) is running, open `http://127.0.0.1:<ADK_WEB_RUN_PORT>` in your browser.
   - Select `happy_math_agent` and try prompts such as:
     - *"Check enrollment ENR001 and tell me if it is eligible for a refund."*
     - *"What is the current local time and weather in Jakarta?"*
   - The ADK Web UI displays agent routing (`happy_math_coordinator` → `refund_specialist` / `location_assistant`), MCP tool calls, and responses.

2. **ADK FastAPI Endpoint (`/ask` & `/health`)**
   - Check service health:
     ```bash
     curl http://127.0.0.1:<ADK_API_RUN_PORT>/health
     ```
   - Send a prompt:
     ```bash
     curl -X POST http://127.0.0.1:<ADK_API_RUN_PORT>/ask \
       -H "Content-Type: application/json" \
       -d '{"prompt": "List enrollments for STU001", "user_id": "demo_user"}'
     ```

3. **MCP Tool Smoke Test**
   - With `mcp-service` running, test `get_location_time_and_weather`:
     ```bash
     make test-mcp-datetime
     ```

---

## Makefile Reference

| Target | Description |
| :--- | :--- |
| `make help` | Show all available Makefile targets |
| `make sync` | Sync all `uv` workspace packages (`uv sync --all-packages`) |
| `make check` | Run import smoke checks for `mcp-service`, `api-service`, and `adk-service` |
| `make setup-db` | Initialize `happy_math_subscription.db` via `api-service/setup_database.py` |
| `make run-api` | Start `api-service` with `uvicorn` |
| `make run-mcp` | Start `mcp-service` with `uvicorn` |
| `make run-adk-api` | Start `adk-service` FastAPI server (`/health`, `/ask`) |
| `make run-adk-web` | Start the Google ADK Web UI |
| `make run-all` | Start `api-service`, `mcp-service`, `adk-service` API, and ADK Web UI |
| `make test-mcp-datetime` | Test `get_location_time_and_weather` against the running MCP server |
| `make clean` | Remove `__pycache__`, `.pytest_cache`, and `.ruff_cache` directories |

---

## Additional Documentation

- [GEMINI.md](GEMINI.md) — Agent steering rules and coding standards
- [project-map.md](project-map.md) — Detailed directory map and entry points
- [project-catalog.md](project-catalog.md) — Endpoints, MCP tools, and dependencies
- [project-architecture.md](project-architecture.md) — Architecture diagram and data flows
- [docs/project-artifacts/PROJECT_CONTEXT.md](docs/project-artifacts/PROJECT_CONTEXT.md) — Project context and lifecycle docs
