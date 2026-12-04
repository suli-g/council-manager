---
name: council-standards
description: >-
  Manage and enforce SQLite-backed content-generation standards for a project via
  council-manager MCP tools. Use when initializing a project's council, adding/listing/removing
  standards, or verifying generated code, docs, specs, or plans against DB-driven rules.
---

# Council Standards Enforcement

Use this skill to define project standards in SQLite and verify generated content against them in a single-agent pass.

## 1. Initialize or Inspect a Project

1. Resolve `project_name` (defaults to current workspace folder name).
2. Call `list_projects()` to check if `project_name` already exists.
3. If missing, ask the user which template to use (`software`, `education`, `marketing`, `general`) or custom teams, then call `init_project(project_name=..., template=...)`.

## 2. Manage Content-Generation Standards

* **Add a standard:** `add_standard(project_name, title, rule, category="general", severity="MUST")`
  * `severity` must be `MUST`, `SHOULD`, or `MAY`.
  * `category` groups rules (e.g., `code`, `docs`, `style`, `security`, `testing`, `general`).
* **List active standards:** `list_standards(project_name, category=None, active_only=True)`
* **Deactivate a standard:** `remove_standard(project_name, standard_id)`

## 3. Pre-Output Standards Verification Pass

Before delivering any generated artifact (code, docs, specs, plans):

1. Call `get_context(project_name)` to load active standards, teams, recent decisions, and open roadmap tasks.
2. Check every generated change/section against all active `MUST` standards and ratified decisions:
   * Fix any `MUST` violations before outputting.
   * Address `SHOULD` rules or explicitly note justified exceptions.
3. Keep the check concise — report standards verified or flag any conflict as a `/proposal` if an architectural decision needs changing.
