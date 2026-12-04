"""
Council Manager MCP Server.

Exposes deterministic SQLite-backed governance, council proposal/deliberation,
ratification, roadmap, CSV migration, and content-standards tools over Stdio MCP.
"""

from typing import Any
from mcp.server.mcpserver import MCPServer
from council_manager.core.service import council_service

mcp = MCPServer(
    "council-manager",
    instructions=(
        "Deterministic SQLite-backed council governance and content-generation standards server. "
        "Default project_name to the current workspace folder name when omitted."
    ),
)


@mcp.tool()
def list_projects() -> list[str]:
    """List all initialized governance project names stored in the database directory."""
    return council_service.list_projects()


@mcp.tool()
def init_project(
    project_name: str,
    template: str = "software",
    custom_teams: list[dict[str, Any]] | None = None,
    standards: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Initialize a project SQLite governance database with council teams and optional initial standards.

    Args:
        project_name: Logical project name or workspace path (normalized to slug).
        template: Built-in council template ('software', 'education', 'marketing', 'general').
        custom_teams: Optional list of team dicts ({id, name, paradigm_specialty, vote_weight}).
        standards: Optional list of initial standards ({title, rule, category, severity, id}).
    """
    return council_service.init_project(
        project_name=project_name,
        template=template,
        custom_teams=custom_teams,
        standards=standards,
    )


@mcp.tool()
def get_context(project_name: str, decision_limit: int = 10) -> str:
    """Retrieve token-optimized governance context (active standards, teams, decisions, roadmap)."""
    return council_service.get_context(
        project_name=project_name, decision_limit=decision_limit
    )


@mcp.tool()
def list_teams(project_name: str) -> list[dict[str, Any]]:
    """List all active council specialist teams and vote weights for a project."""
    return council_service.list_teams(project_name=project_name)


@mcp.tool()
def upsert_team(
    project_name: str,
    team_id: str,
    name: str,
    paradigm_specialty: str,
    vote_weight: int = 10,
) -> dict[str, Any]:
    """Create or update a council team persona and its vote weight."""
    return council_service.upsert_team(
        project_name=project_name,
        team_id=team_id,
        name=name,
        paradigm_specialty=paradigm_specialty,
        vote_weight=vote_weight,
    )


@mcp.tool()
def add_standard(
    project_name: str,
    title: str,
    rule: str,
    category: str = "general",
    severity: str = "MUST",
    standard_id: str | None = None,
) -> dict[str, Any]:
    """Add a content-generation or engineering standard to the project's SQLite database.

    Args:
        project_name: Project identifier.
        title: Short title of the standard.
        rule: Concrete, verifiable rule text enforced before delivering generated content.
        category: Domain tag (e.g., 'code', 'docs', 'style', 'security', 'general').
        severity: 'MUST', 'SHOULD', or 'MAY'.
        standard_id: Optional ID (defaults to next STD-NNN).
    """
    return council_service.add_standard(
        project_name=project_name,
        title=title,
        rule=rule,
        category=category,
        severity=severity,
        standard_id=standard_id,
    )


@mcp.tool()
def list_standards(
    project_name: str,
    category: str | None = None,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    """List registered content-generation standards for a project."""
    return council_service.list_standards(
        project_name=project_name,
        category=category,
        active_only=active_only,
    )


@mcp.tool()
def remove_standard(project_name: str, standard_id: str) -> dict[str, Any]:
    """Deactivate a standard by ID (sets active=False while preserving history)."""
    return council_service.remove_standard(
        project_name=project_name, standard_id=standard_id
    )


@mcp.tool()
def create_proposal(
    project_name: str,
    topic: str,
    description: str,
    options: list[str],
    proposal_id: str | None = None,
) -> dict[str, Any]:
    """Create a new governance proposal with at least 2 options (including a Contrarian option)."""
    return council_service.create_proposal(
        project_name=project_name,
        topic=topic,
        description=description,
        options=options,
        proposal_id=proposal_id,
    )


@mcp.tool()
def record_deliberation(
    project_name: str,
    proposal_id: str,
    rationales: list[dict[str, Any]],
    votes: list[dict[str, Any]] | None = None,
    mode: str = "single_agent",
) -> dict[str, Any]:
    """Persist structured team rationales and votes, moving the proposal to RATIFICATION_PENDING.

    Args:
        project_name: Project identifier.
        proposal_id: Target proposal ID (e.g., 'DEC-001').
        rationales: List of dicts (e.g. {team_id, stance, motivation, suggestion}).
        votes: Optional list of vote dicts (e.g. {team_id, vote, rationale}).
        mode: 'single_agent' (default) or 'multi_agent'.
    """
    return council_service.record_deliberation(
        project_name=project_name,
        proposal_id=proposal_id,
        rationales=rationales,
        votes=votes,
        mode=mode,
    )


@mcp.tool()
def ratify_proposal(
    project_name: str,
    proposal_id: str,
    decision_option: str,
    rationale: str | None = None,
    roadmap_task_id: str | None = None,
    human_ratified: bool = False,
    verification_token: str | None = None,
) -> dict[str, Any]:
    """Ratify a proposal after explicit human selection and record the decision + alternatives.

    Requires human_ratified=True (after user confirmation) or a valid verification_token.
    """
    return council_service.ratify_proposal(
        project_name=project_name,
        proposal_id=proposal_id,
        decision_option=decision_option,
        rationale=rationale,
        roadmap_task_id=roadmap_task_id,
        human_ratified=human_ratified,
        verification_token=verification_token,
    )


@mcp.tool()
def list_proposals(
    project_name: str, status: str | None = None
) -> list[dict[str, Any]]:
    """List proposals for a project, optionally filtered by status."""
    return council_service.list_proposals(project_name=project_name, status=status)


@mcp.tool()
def get_proposal(project_name: str, proposal_id: str) -> dict[str, Any]:
    """Retrieve a single proposal's full details, rationales, and votes."""
    return council_service.get_proposal(
        project_name=project_name, proposal_id=proposal_id
    )


@mcp.tool()
def list_decisions(project_name: str) -> list[dict[str, Any]]:
    """List all ratified decisions and their rejected alternatives for a project."""
    return council_service.list_decisions(project_name=project_name)


@mcp.tool()
def list_roadmap(project_name: str) -> list[dict[str, Any]]:
    """List all roadmap tasks ordered by phase and ID for a project."""
    return council_service.list_roadmap(project_name=project_name)


@mcp.tool()
def update_roadmap(
    project_name: str,
    task_id: str | None = None,
    status: str | None = None,
    phase: int | None = None,
    task: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Create or update a roadmap task in the project's SQLite database."""
    return council_service.update_roadmap(
        project_name=project_name,
        task_id=task_id,
        status=status,
        phase=phase,
        task=task,
        notes=notes,
    )


@mcp.tool()
def import_csv(project_name: str, csv_dir: str) -> dict[str, Any]:
    """Import semicolon-delimited governance CSV files from csv_dir into SQLite."""
    return council_service.import_csv(project_name=project_name, csv_dir=csv_dir)


@mcp.tool()
def export_csv(project_name: str, csv_dir: str) -> dict[str, Any]:
    """Export the project's SQLite governance tables to semicolon-delimited CSV files."""
    return council_service.export_csv(project_name=project_name, csv_dir=csv_dir)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
