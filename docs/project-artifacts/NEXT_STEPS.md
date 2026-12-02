# Next Steps

## Current objective

Verify the existing `api-service`, `mcp-service`, and `adk-service` setup and establish automated tests.

## Next recommended task

1. **Run smoke checks (`make check`)**
   - **Rationale**: Verify `fastmcp`, `fastapi`, `google.adk`, and `litellm` imports across all workspace packages.
   - **Acceptance Criteria**: `make check` exits with code 0.

## Prioritized backlog (Proposed)
2. **Verify `get_refund_status` route alignment (`mcp-service/server.py` vs `api-service/main.py`)**
   - **Rationale**: `mcp-service/server.py` calls `GET /enrollments/{enrollment_id}/status`, whereas `api-service/main.py` defines `PATCH /enrollments/{enrollment_id}/status` and `GET /enrollments/{enrollment_id}`.
   - **Acceptance Criteria**: Confirm intended route and align `mcp-service` or `api-service` if needed.
3. **Add automated tests (`tests/`)**
   - **Rationale**: No test directory currently exists; unit/integration tests for `api-service` and `mcp-service` will prevent regressions.
   - **Acceptance Criteria**: `pytest` suite covering enrollment/refund endpoints and MCP tool wrappers passes.

## Open Questions

- What UI framework and scope are planned for `frontend/`?
