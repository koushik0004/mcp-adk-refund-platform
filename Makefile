.PHONY: help sync check check-mcp check-api check-adk setup-db run-api run-mcp run-adk-api run-adk-web run-all test-mcp-datetime clean

help: ## Show available Makefile targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

sync: ## Sync all workspace packages with uv
	uv sync --all-packages

check: check-mcp check-api check-adk ## Run import smoke checks for all services

check-mcp: ## Verify FastMCP import in mcp-service
	uv run --package mcp-service python -c "import fastmcp; print('FastMCP OK')"

check-api: ## Verify FastAPI import in api-service
	uv run --package api-service python -c "import fastapi; print('FastAPI OK')"

check-adk: ## Verify Google ADK and LiteLLM imports in adk-service
	uv run --package adk-service python -c "import google.adk, litellm; print('ADK + LiteLLM OK')"

setup-db: ## Initialize the SQLite database for api-service
	uv run --package api-service python api-service/setup_database.py

run-api: ## Start the FastAPI server for api-service
	@set -a && . api-service/.env && set +a && uv run --package api-service uvicorn main:app --app-dir api-service --reload --port $$FASTAPI_RUNING_PORT

run-mcp: ## Start the FastMCP server for mcp-service
	@set -a && . mcp-service/.env && set +a && uv run --package mcp-service uvicorn server:app --app-dir mcp-service --reload --port $$FAST_MCP_PORT

run-adk-api: ## Start the FastAPI server for adk-service
	@set -a && . adk-service/.env && set +a && uv run --package adk-service uvicorn app:app --app-dir adk-service --reload --port $$ADK_API_RUN_PORT

run-adk-web: ## Start the ADK Web UI for adk-service
	@set -a && . adk-service/.env && set +a && uv run --package adk-service adk web --port $$ADK_WEB_RUN_PORT adk-service

run-all: ## Start api-service, then mcp-service, then adk-service (api + web)
	@set -a && . api-service/.env && . mcp-service/.env && . adk-service/.env && set +a; \
	uv run --package api-service uvicorn main:app --app-dir api-service --reload --port $$FASTAPI_RUNING_PORT & \
	API_PID=$$!; \
	trap 'kill $$API_PID $$MCP_PID $$ADK_API_PID 2>/dev/null || true' EXIT INT TERM; \
	sleep 2; \
	uv run --package mcp-service uvicorn server:app --app-dir mcp-service --reload --port $$FAST_MCP_PORT & \
	MCP_PID=$$!; \
	sleep 2; \
	uv run --package adk-service uvicorn app:app --app-dir adk-service --reload --port $$ADK_API_RUN_PORT & \
	ADK_API_PID=$$!; \
	uv run --package adk-service adk web --port $$ADK_WEB_RUN_PORT adk-service

# --- Testing ---
test-mcp-datetime: ## Test get_location_datetime_via_search tool on running MCP server
	@set -a && . mcp-service/.env && set +a && \
	printf '%s\n' \
		"import asyncio" \
		"import json" \
		"from fastmcp import Client" \
		"async def main():" \
		"    async with Client('http://127.0.0.1:$$FAST_MCP_PORT/mcp') as c:" \
		"        tools = await c.list_tools()" \
		"        print([t.name for t in tools])" \
		"        res = await c.call_tool('get_location_time_and_weather', {'location': 'Jakarta'})" \
		"        print(res)" \
		"        print(json.dumps(res.data, indent=2))" \
		"asyncio.run(main())" | uv run --package mcp-service python -

clean: ## Remove Python cache files
	find . -type d \( -name "__pycache__" -o -name ".pytest_cache" -o -name ".ruff_cache" \) -exec rm -rf {} +
