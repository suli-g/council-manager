import pytest
from council_manager.core.gatekeeper import GatekeeperViolationError
from council_manager.core.service import council_service


def test_full_governance_lifecycle_single_and_multi_mode():
    # 1. Initialize project with software template and an initial standard
    init_res = council_service.init_project(
        project_name="Demo App",
        template="software",
        standards=[
            {
                "title": "Type Safety",
                "rule": "Use explicit return types on public service methods.",
                "category": "code",
                "severity": "MUST",
            }
        ],
    )
    assert init_res["project_id"] == "demo_app"
    assert init_res["teams_count"] == 7
    assert init_res["active_standards_count"] == 1
    assert "demo_app" in council_service.list_projects()

    # 2. Standards CRUD
    std2 = council_service.add_standard(
        project_name="demo_app",
        title="Concise Docs",
        rule="Keep docstrings concise.",
        category="docs",
        severity="SHOULD",
    )
    assert std2["id"] == "STD-002"
    assert len(council_service.list_standards("demo_app")) == 2

    removed = council_service.remove_standard("demo_app", "STD-002")
    assert removed["active"] is False
    assert len(council_service.list_standards("demo_app", active_only=True)) == 1
    assert len(council_service.list_standards("demo_app", active_only=False)) == 2

    # 3. Roadmap & Context
    task = council_service.update_roadmap(
        project_name="demo_app",
        phase=1,
        task="Build MCP Server",
        status="IN_PROGRESS",
    )
    assert task["id"] == "P1-01"

    ctx = council_service.get_context("demo_app")
    assert "STD-001" in ctx
    assert "STD-002" not in ctx
    assert "Team G (Contrarians" in ctx
    assert "P1-01: Build MCP Server" in ctx

    # 4. Proposal + Single-Agent Deliberation + Gatekeeper + Ratification
    prop = council_service.create_proposal(
        project_name="demo_app",
        topic="Cache Strategy",
        description="Choose caching strategy for context reads.",
        options=["In-memory TTL cache", "Direct SQLite reads (Contrarian)"],
    )
    assert prop["id"] == "DEC-001"
    assert prop["status"] == "DELIBERATION_PENDING"

    delib = council_service.record_deliberation(
        project_name="demo_app",
        proposal_id="DEC-001",
        rationales=[
            {
                "team_id": "A",
                "stance": "Direct SQLite reads (Contrarian)",
                "motivation": "Avoid stale state",
                "suggestion": "Keep reads stateless",
            }
        ],
        votes=[
            {
                "team_id": "A",
                "vote": "Direct SQLite reads (Contrarian)",
                "rationale": "Stateless is simpler",
            }
        ],
        mode="single_agent",
    )
    assert delib["status"] == "RATIFICATION_PENDING"
    assert delib["mode"] == "single_agent"

    with pytest.raises(GatekeeperViolationError):
        council_service.ratify_proposal(
            project_name="demo_app",
            proposal_id="DEC-001",
            decision_option="Direct SQLite reads (Contrarian)",
            human_ratified=False,
        )

    ratified = council_service.ratify_proposal(
        project_name="demo_app",
        proposal_id="DEC-001",
        decision_option="Direct SQLite reads (Contrarian)",
        rationale="Stateless reads eliminate cache invalidation bugs.",
        roadmap_task_id="P1-01",
        human_ratified=True,
    )
    assert ratified["status"] == "RATIFIED"
    assert ratified["alternatives_recorded"] == 1

    decisions = council_service.list_decisions("demo_app")
    assert len(decisions) == 1
    assert decisions[0]["decision"] == "Direct SQLite reads (Contrarian)"
    assert decisions[0]["alternatives"][0]["option"] == "In-memory TTL cache"

    roadmap = council_service.list_roadmap("demo_app")
    assert roadmap[0]["status"] == "DONE"


def test_validation_errors():
    council_service.init_project("val_proj", template="general")
    with pytest.raises(ValueError):
        council_service.create_proposal(
            project_name="val_proj",
            topic="Too few options",
            description="Only one option",
            options=["Only one"],
        )
    with pytest.raises(ValueError):
        council_service.add_standard(
            project_name="val_proj",
            title="Bad Severity",
            rule="Invalid severity",
            severity="CRITICAL",
        )
    with pytest.raises(ValueError):
        council_service.upsert_team(
            project_name="non_existent",
            team_id="A",
            name="X",
            paradigm_specialty="Y",
        )
