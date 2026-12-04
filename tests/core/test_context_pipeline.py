from council_manager.core.context_pipeline import (
    ContextPipeline,
    DecisionsFilter,
    RoadmapFilter,
    StandardsFilter,
    TeamsFilter,
)
from council_manager.db import Decision, Project, RoadmapTask, Standard, Team, db_manager


def test_context_pipeline_with_standards():
    project_name = "pipe_project"
    with db_manager.session_scope(project_name) as session:
        session.add(Project(id=project_name, name="Pipe Project"))
        session.add(
            Team(
                id="A",
                name="Functional Specialists",
                vote_weight=10,
                paradigm_specialty="Functional",
            )
        )
        session.add_all(
            [
                Standard(
                    id="STD-002",
                    project_id=project_name,
                    category="docs",
                    title="Docstrings",
                    rule="Document all public functions.",
                    severity="SHOULD",
                    active=True,
                ),
                Standard(
                    id="STD-001",
                    project_id=project_name,
                    category="code",
                    title="SQLAlchemy 2.0",
                    rule="Always use select() instead of session.query().",
                    severity="MUST",
                    active=True,
                ),
                Standard(
                    id="STD-003",
                    project_id=project_name,
                    category="code",
                    title="Retired Rule",
                    rule="Should not appear.",
                    severity="MUST",
                    active=False,
                ),
            ]
        )
        session.add(
            Decision(
                id="DEC-001",
                project_id=project_name,
                topic="Test Topic",
                decision="Use Python",
                rationale="Pure choice",
            )
        )
        session.add(
            RoadmapTask(
                id="P1-01",
                project_id=project_name,
                phase=1,
                task="Init db",
                status="DONE",
            )
        )

    pipeline = ContextPipeline(
        [StandardsFilter(), TeamsFilter(), DecisionsFilter(limit=1), RoadmapFilter()]
    )
    output = pipeline.execute(project_name)

    assert "### Active Content Standards" in output
    assert "**[MUST] [code] STD-001 — SQLAlchemy 2.0**" in output
    assert "**[SHOULD] [docs] STD-002 — Docstrings**" in output
    assert "STD-003" not in output
    assert output.index("STD-001") < output.index("STD-002")
    assert "### Active Specialist Teams" in output
    assert "- Team A (Functional Specialists, weight 10): Functional" in output
    assert "### Recent Ratified Decisions" in output
    assert "- **DEC-001**: Test Topic (Decision: Use Python)" in output
    assert "### Roadmap Status Summary" in output
    assert "Overall Progress: 100% (1/1 tasks completed)" in output
