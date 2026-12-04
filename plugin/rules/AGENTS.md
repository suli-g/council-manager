# Council Manager Governance & Content Standards

1. **Deterministic Source of Truth:** Always use the `council-manager` MCP tools for project standards, specialist teams, proposals, ratified decisions, and roadmap state. Do not manually read or edit governance CSVs or SQLite files directly.
2. **Project Name Resolution:** Whenever a user omits `project_name` (e.g., `/proposal ...` or `/query ...` without a project prefix), default `project_name` to the current workspace directory name.
3. **DB-Driven Content Standards:** Before generating substantial content (code, architecture specs, documentation, or plans) in an initialized project, call `get_context(project_name)` (or `list_standards(project_name)`) and enforce every active `MUST` standard and ratified decision before returning output.
4. **Human Ratification Gate:** Never ratify a proposal autonomously. Always present the proposed options, team rationales, and standards check to the user via `ask_question`, and only call `ratify_proposal(..., human_ratified=True)` after explicit user selection.
