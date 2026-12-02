# GEMINI.md — Agent Steering & Project Rules

This file provides persistent steering instructions, coding standards, security rules, and documentation links for AI agents working in `mcp-adk-refund-platform`.

## Project Overview

`mcp-adk-refund-platform` is a multi-service Python (`>=3.13`, `uv` workspace) platform for **Happy Math** course enrollment lookups, refund requests, and location/weather queries, built with:
- **api-service**: FastAPI + SQLite (`happy_math_subscription.db`)
- **mcp-service**: FastMCP server exposing enrollment/refund and Tavily-backed location/weather tools
- **adk-service**: Google ADK multi-agent system (`happy_math_coordinator`, `refund_specialist`, `location_assistant`) with FastAPI (`/ask`, `/health`) and ADK Web UI
- **frontend**: Workspace member placeholder (`frontend/pyproject.toml`, no source files yet)

## Documentation Index

- [PROJECT_CONTEXT.md](docs/project-artifacts/PROJECT_CONTEXT.md) — Entry-point snapshot, stack, current state, and navigation
- [PROJECT_PROGRESS.md](docs/project-artifacts/PROJECT_PROGRESS.md) — Implementation phases and verification status
- [PROJECT_CHANGELOG.md](docs/project-artifacts/PROJECT_CHANGELOG.md) — Dated record of changes, decisions, and verification evidence
- [NEXT_STEPS.md](docs/project-artifacts/NEXT_STEPS.md) — Prioritized immediate plan and open questions
- [project-map.md](project-map.md) — Directory structure, entry points, and responsibilities
- [project-catalog.md](project-catalog.md) — Modules, classes, functions, MCP tools, endpoints, and dependencies
- [project-architecture.md](project-architecture.md) — Component responsibilities, integration boundaries, and data flows
- [skills.md](skills.md) — Repository-specific operational skills and workflows

## Coding & Operational Standards

1. **Package Management**: Use `uv` (`uv sync --all-packages`, `uv run --package <pkg> ...`). Python `>=3.13` is required.
2. **Service Isolation**: Each service (`api-service`, `mcp-service`, `adk-service`, `frontend`) is a `uv` workspace member with its own `pyproject.toml`.
3. **Database**: `api-service/main.py` connects to `happy_math_subscription.db` at the repository root with `PRAGMA foreign_keys = ON`. Initialize via `make setup-db`.
4. **Environment Variables**: Services load `.env` files (e.g., `api-service/.env`, `mcp-service/.env`, `adk-service/.env`). Never commit or print `.env` values, API keys (`TAVILY_API_KEY`, `OPENROUTER_API_KEY`), or credentials.
5. **Verification**: Do not claim tests or checks pass unless actually run and observed passing.
