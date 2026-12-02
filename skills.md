# Repository Skills

Operational workflows for maintaining project context and investigating code in `mcp-adk-refund-platform`:

- **`context-sync`**: Incrementally update `project-map.md`, `project-catalog.md`, `project-architecture.md`, and `docs/project-artifacts/PROJECT_CONTEXT.md` after structural, dependency, or architectural changes.
- **`generate-code-flow`**: Trace execution paths across `adk-service`, `mcp-service`, and `api-service` and produce Mermaid sequence/flow diagrams with file references.
- **`amend-context-doc`**: Make targeted updates to architectural decisions and stable steering rules in `GEMINI.md` or `project-architecture.md`.

Available installed skills under `.agents/skills/`:
- `gemini-project-init`: Initialize, inspect, generate, and maintain project context and lifecycle documentation.
- `repository-assistant`: Workspace assistant for code investigation, architecture documentation, targeted QA, and step-by-step issue resolution.
- `safe-bug-planner`: Root-cause diagnosis and fix planning before modifying files.
- `tag-code-explorer`: Rapid exploration and walkthroughs of Git branches or tags.
