# Project Context

## Project overview

`mcp-adk-refund-platform` is a multi-service Python platform for **Happy Math** course enrollment lookups, refund request handling, and location/weather queries, powered by FastAPI, FastMCP, and Google ADK.

## Technology stack

- **Language & Package Manager**: Python `>=3.13`, `uv` workspace (`pyproject.toml`, `uv.lock`)
- **API Service**: FastAPI + SQLite (`happy_math_subscription.db`)
- **MCP Service**: FastMCP (`fastmcp>=4.2.6`), `httpx`, `tavily-python`, `zoneinfo`
- **ADK Service**: Google ADK (`google.adk`), `LiteLlm` (OpenRouter / Gemini), FastAPI, ADK Web UI
- **Frontend**: `frontend/` workspace member (placeholder `pyproject.toml` only)

## High-Level Architecture

`adk-service` hosts a multi-agent system (`happy_math_coordinator`, `refund_specialist`, `location_assistant`) that connects to `mcp-service` over Streamable HTTP (`/mcp`). `mcp-service` exposes enrollment/refund tools backed by `api-service` REST endpoints and location/weather tools backed by Tavily and `ZoneInfo`.

## Current State

- Core `api-service`, `mcp-service`, and `adk-service` implementations are present in the repository.
- No automated test suite (`tests/` directory) exists yet; `Makefile` provides `check` (import smoke checks) and `test-mcp-datetime` (manual MCP client script).
- `frontend/` has no source files yet.

## Constraints

- Services rely on `.env` files (`api-service/.env`, `mcp-service/.env`, `adk-service/.env`) for ports and API keys (`TAVILY_API_KEY`, `OPENROUTER_API_KEY`).
- Never expose secrets or `.env` values in documentation or logs.

## Documentation Navigation & Context handoff

- [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) — Implementation phases and verification status
- [PROJECT_CHANGELOG.md](PROJECT_CHANGELOG.md) — Dated record of changes and verification evidence
- [NEXT_STEPS.md](NEXT_STEPS.md) — Prioritized immediate plan and open questions
- [GEMINI.md](../../GEMINI.md) — Agent steering rules and coding standards
- [project-map.md](../../project-map.md) — Directory structure and entry points
- [project-catalog.md](../../project-catalog.md) — Modules, endpoints, MCP tools, and dependencies
- [project-architecture.md](../../project-architecture.md) — Architecture and data flows
- [skills.md](../../skills.md) — Operational skills and workflows
