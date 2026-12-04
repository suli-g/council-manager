# Project Governance & Workflow

This workspace uses the `council-manager` **MCP Server + Antigravity Plugin** (`v1.0.0`).

## Deterministic Source-of-Truth (MCP Encapsulation)

All governance state—active content-generation standards, specialist teams, proposals, ratified decisions, alternatives, roadmap tasks, and audits—is stored canonically in SQLite (`~/.council_manager/databases/<project-name>/governance.db`) and accessed exclusively through the `council-manager` MCP tools:

* **Project discovery & setup:** `list_projects`, `init_project`
* **Context & standards:** `get_context`, `add_standard`, `list_standards`, `remove_standard`
* **Teams:** `list_teams`, `upsert_team`
* **Proposals & ratification:** `create_proposal`, `record_deliberation`, `ratify_proposal`, `list_proposals`, `get_proposal`, `list_decisions`
* **Roadmap:** `list_roadmap`, `update_roadmap`
* **Optional CSV migration:** `import_csv`, `export_csv` (semicolon `;` delimited)

Do not manually list or read files inside `.agents/` to bypass the database.

## Execution Model (Single-Agent Default + Optional Multi-Agent)

* **Default (Single-Agent):** For `/proposal` (`PROPOSAL:`) and `/query` (`QUERY:`), the host agent loads context via `get_context(project_name)` and synthesizes all team perspectives (including **Contrarians**) and standards checks in one pass, persisting results deterministically with `record_deliberation(..., mode="single_agent")`.
* **Optional (`--multi-agent`):** When `--multi-agent` is requested, spawn parallel Antigravity subagents (one per active team from `list_teams`), then persist their collected outputs via `record_deliberation(..., mode="multi_agent")`.
* **Project Name Default:** When `project_name` is omitted in `/proposal` or `/query`, default to the current workspace folder name.

## Mandatory Rules

1. **Standards Verification:** Before delivering substantial generated code, docs, specs, or plans in an initialized project, call `get_context(project_name)` and verify compliance against every active `MUST` standard and ratified decision.
2. **Human Ratification Gate:** Never call `ratify_proposal` autonomously. Always present the proposed options, team votes/rationales, and standards check to the user via `ask_question`, and pass `human_ratified=True` only after explicit human selection.
3. **Read-Only Queries:** `/query` (`QUERY:`) must never mutate proposals, decisions, or standards.
