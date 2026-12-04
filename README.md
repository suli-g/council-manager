# Council Manager

**v1.0.0** — Deterministic SQLite-backed council governance and content-generation standards exposed as an **MCP Server** and packaged as an **Antigravity Plugin**.

Council Manager runs single-agent deliberations by default inside your host Antigravity agent (with zero external LLM SDK dependencies), supports optional parallel subagent deliberation (`--multi-agent`), enforces DB-driven content standards, and gates every proposal ratification behind explicit human approval.

---

## Architecture

- **MCP Server (`council_manager/mcp_server.py`)**: Stdio server powered by `mcp` (`MCPServer`), exposing deterministic SQLite CRUD and workflow tools.
- **Core Service (`council_manager/core/service.py`)**: Project initialization, content standards management, proposal/deliberation persistence, human-gated ratification (`GatekeeperMiddleware`), roadmap tracking, and pipe-and-filter context compaction (`ContextPipeline` + `StandardsFilter`).
- **Database (`council_manager/db/`)**: Isolated per-project SQLite databases stored at `~/.council_manager/databases/<project-name>/governance.db` (configurable via `COUNCIL_DATABASE_DIR`) with optional semicolon-delimited CSV import/export (`import_csv`, `export_csv`).
- **Antigravity Plugin (`plugin/`)**: Includes `plugin.json`, `mcp_config.json`, always-on governance rules (`rules/AGENTS.md`), and skills:
  - `/proposal [project-name] <description>` (`--multi-agent` optional)
  - `/query [project-name] <question>` (`--multi-agent` optional)
  - `council-standards` for managing and verifying DB-driven content standards

---

## Installation & Setup

### 1. Sync Dependencies with `uv`
```bash
uv sync
```

### 2. Install the Antigravity Plugin
Copy the `plugin/` directory to your global Antigravity plugins folder (`~/.gemini/config/plugins/council-manager/`), or let Antigravity load it directly from `plugin/`.

`plugin/mcp_config.json` launches the server via:
```bash
uv --directory B:/projects/council_manager run council-manager-mcp
```

---

## MCP Tools

| Category | Tools |
|---|---|
| **Projects** | `list_projects`, `init_project`, `get_context` |
| **Standards** | `add_standard`, `list_standards`, `remove_standard` |
| **Teams** | `list_teams`, `upsert_team` |
| **Proposals & Decisions** | `create_proposal`, `record_deliberation`, `ratify_proposal`, `list_proposals`, `get_proposal`, `list_decisions` |
| **Roadmap** | `list_roadmap`, `update_roadmap` |
| **CSV Migration (Optional)** | `import_csv`, `export_csv` |

---

## Development & Testing

```bash
uv run pytest -v
```
