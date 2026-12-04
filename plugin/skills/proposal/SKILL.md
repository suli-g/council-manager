---
name: proposal
description: >-
  Run the formal /proposal [project-name] <description> (or PROPOSAL: ...) council workflow
  via council-manager MCP tools. Uses streamlined single-agent deliberation by default, or
  optional parallel subagents with --multi-agent, followed by mandatory human ratification.
---

# Council Proposal Workflow (`/proposal`)

Supports `/proposal [project-name] <description>` and `PROPOSAL: <description>` (with optional `--multi-agent`).

## Step 1: Parse Arguments & Resolve Project

1. Check if `--multi-agent` is specified (`mode = "multi_agent"` vs default `"single_agent"`).
2. If the first argument matches an existing project in `list_projects()` (or looks like an explicit project slug before the proposal description), use it as `project_name`; otherwise default `project_name` to the current workspace folder name.
3. Call `get_context(project_name)`.
4. If the project is not initialized, ask the user via `ask_question` whether to initialize it with `init_project(project_name, template=...)` first.

## Step 2: Frame Options & Create Proposal

1. Formulate a concise `topic` and at least **2 distinct options** — always include a **Contrarian / minimal** alternative alongside primary approaches.
2. Check alignment against active `MUST` standards and existing ratified decisions from `get_context`.
3. Call `create_proposal(project_name, topic, description, options)` to persist the proposal in SQLite and obtain its `proposal_id` (e.g., `DEC-001`).

## Step 3: Deliberation & Weighted Vote Recording

### Default: Single-Agent Mode (`mode="single_agent"`)
1. In one pass inside your context, adopt each active team persona returned by `get_context` / `list_teams` (including **Contrarians**).
2. Evaluate every option against each team's specialty and the project's active content standards.
3. Compute each team's stance/rationale and blind vote (`{team_id, stance, motivation, suggestion}` and `{team_id, vote, rationale}`).

### Optional: Multi-Agent Mode (`--multi-agent`)
1. Call `list_teams(project_name)` to fetch all active teams.
2. Spawn parallel Antigravity subagents (`invoke_subagent`, one per team persona) passing the proposal topic, description, options, and `get_context` summary, asking each for its structured stance, rationale, and preferred option.
3. Wait for all subagent responses and collect their rationales and votes.

### Persist Deliberation Deterministically
Call `record_deliberation(project_name, proposal_id, rationales, votes, mode=mode)` to move the proposal to `RATIFICATION_PENDING`.

## Step 4: Mandatory Human Ratification Gate

1. Present a concise summary table of team votes (weighted tally), Contrarian critique, standards impact, and available options to the user via `ask_question`.
2. **Do NOT call `ratify_proposal` until the user explicitly chooses an option.**
3. Once the user selects an option (and optionally a roadmap task to mark `DONE`), call:
   `ratify_proposal(project_name, proposal_id, decision_option=selected_option, rationale=..., roadmap_task_id=..., human_ratified=True)`
4. Confirm the ratified `DEC-NNN` ID and updated status.
