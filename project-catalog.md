# Project Catalog

## Workspace Dependencies (`pyproject.toml`)

- Python `>=3.13`, managed with `uv` workspace (`api-service`, `mcp-service`, `adk-service`, `frontend`).
- Root dependencies: `fastmcp>=4.2.6`, `httpx>=0.29.0`, `python-dotenv>=1.2.4`, `tavily-python>=0.8.5`.

## `api-service` (`api-service/main.py`)

- **App**: `FastAPI(title="Happy Math Subscription Refund API")`
- **Database**: `DB_PATH = <repo_root>/happy_math_subscription.db`, `get_conn()` enables `PRAGMA foreign_keys = ON`.
- **Models**:
  - `RefundRequestCreate(reason: str)`
  - `RefundStatusPatch(status: Literal["active", "refund_requested", "refunded"], refund_reason: str | None = None)`
  - `RefundCreate(order_id: str, amount: float, reason: str)`
  - `RefundStatusUpdate(status: Literal["approved", "rejected"])`
- **Endpoints**:
  - `GET /enrollments/{enrollment_id}` — Fetch single enrollment joined with `students` and `courses`.
  - `GET /enrollments?student_id=...` — List enrollments for a `student_id`.
  - `POST /enrollments/{enrollment_id}/request-refund` — Transition `active` enrollment to `refund_requested`.
  - `PATCH /enrollments/{enrollment_id}/status` — Update `status` and optional `refund_reason`.

## `mcp-service` (`mcp-service/server.py`)

- **App**: `mcp = FastMCP("HappyMathRefundAndSearchMCP")`
- **MCP Tools**:
  - `list_enrollments(student_id: str | None = None)` — Calls `GET /enrollments`.
  - `get_enrollment(enrollment_id: str)` — Calls `GET /enrollments/{enrollment_id}`.
  - `get_refund_status(enrollment_id: str)` — Calls `GET /enrollments/{enrollment_id}/status` (note: see `PROJECT_PROGRESS.md` / `NEXT_STEPS.md` regarding route alignment with `api-service`).
  - `request_refund(enrollment_id: str, reason: str)` — Calls `POST /enrollments/{enrollment_id}/request-refund`.
  - `get_location_datetime_via_search(location: str)` — Tavily search for current date/time.
  - `get_location_time_and_weather(location: str)` — Tavily search for IANA timezone + `ZoneInfo` local time + Tavily weather search.

## `adk-service` (`adk-service/app.py`)

- **App**: `FastAPI(title="Happy Math ADK Service", lifespan=lifespan)`
- **Agents** (`build_multi_agent_system(mcp_toolset)`):
  - `happy_math_coordinator` (`LlmAgent`) — Routes to `refund_specialist` and `location_assistant`, also has `mcp_toolset`.
  - `refund_specialist` (`LlmAgent`) — Handles enrollment lookups, refund eligibility, and refund requests.
  - `location_assistant` (`LlmAgent`) — Handles local date/time and live weather queries.
- **Endpoints**:
  - `GET /health` — Returns service status, `mcp_server_url`, and `model`.
  - `POST /ask` — Runs `Runner.run_async` with `InMemorySessionService` and returns `AskResponse(session_id, user_id, agent, response, tools_called)`.
- **ADK Web**: `adk-service/adk_web_agents/happy_math_agent/agent.py` loads `adk-service/app.py` and exposes `root_agent` for `adk web`.
