---
name: query
description: >-
  Run a lightweight read-only /query [project-name] <question> (or QUERY: ...) council
  perspective check via council-manager MCP tools without creating or ratifying proposals.
---

# Council Query Workflow (`/query`)

Supports `/query [project-name] <question>` and `QUERY: <question>` (with optional `--multi-agent`).

## Step 1: Resolve Project & Load Context

1. Check if `--multi-agent` is requested.
2. If an explicit `project_name` argument matches a project in `list_projects()`, use it; otherwise default `project_name` to the current workspace folder name.
3. Call `get_context(project_name)` to load active standards, teams, recent decisions, and roadmap state.
   * If the project is not initialized yet, inform the user and offer `init_project` (or answer using general principles if they prefer).

## Step 2: Gather Perspectives (Read-Only)

* **Default (Single-Agent):** Synthesize concise perspectives from each active team in the context (including the **Contrarians**) plus any constraints from active `MUST`/`SHOULD` standards and ratified decisions.
* **Optional (`--multi-agent`):** Spawn parallel subagents (one per active team from `list_teams(project_name)`) to evaluate the question independently, then synthesize their findings.

## Step 3: Output Constraints

* **Strict Read-Only Rule:** Do **NOT** call `create_proposal`, `record_deliberation`, or `ratify_proposal` during a `/query`.
* Present the structured team summary and applicable standards/decisions cleanly, and suggest `/proposal` if the user decides to turn the question into a formal decision.
