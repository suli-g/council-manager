import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from council_manager.db import (
    Alternative,
    AuditDecision,
    AuditLog,
    Decision,
    Project,
    Proposal,
    RoadmapTask,
    Standard,
    Team,
    db_manager,
)


def test_models_crud():
    with db_manager.session_scope("cm_models") as session:
        proj = Project(id="cm", name="Council Manager")
        session.add(proj)

        team = Team(
            id="A",
            name="Functional Specialists",
            vote_weight=10,
            paradigm_specialty="Functional",
        )
        session.add(team)

        standard = Standard(
            id="STD-001",
            project_id="cm",
            category="code",
            title="Pure Functions",
            rule="Prefer pure functions without hidden side effects.",
            severity="MUST",
            active=True,
        )
        session.add(standard)

        proposal = Proposal(
            id="DEC-001",
            project_id="cm",
            topic="Architecture",
            description="Let's build it",
            options=["Alt 1", "Alt 2"],
            rationales=[{"team_id": "A", "rationale": "Very functional"}],
            votes=[{"team_id": "A", "vote": "Alt 1"}],
        )
        session.add(proposal)

        decision = Decision(
            id="DEC-100",
            project_id="cm",
            topic="Architecture",
            decision="Unified SQLite",
            rationale="Simplicity and transactions",
        )
        session.add(decision)
        session.flush()

        alt = Alternative(
            id="ALT-100",
            decision_id="DEC-100",
            option="Mongo",
            pros="None",
            cons="Leakage",
        )
        session.add(alt)

        audit = AuditLog(
            id="AUDIT-100",
            project_id="cm",
            summary="Initial review",
            alignment_score=95.0,
            auditor_team="F",
        )
        session.add(audit)

        task = RoadmapTask(
            id="P1-01",
            project_id="cm",
            phase=1,
            task="DB Init",
            status="DONE",
            notes="Completed",
        )
        session.add(task)

        audit_dec = AuditDecision(
            audit_id="AUDIT-100",
            decision_id="DEC-100",
            project_id="cm",
            status="RESOLVED",
            notes="No issues remaining",
        )
        session.add(audit_dec)
        session.flush()

        db_proj = session.scalar(select(Project).where(Project.id == "cm"))
        assert db_proj is not None
        assert db_proj.name == "Council Manager"

        db_std = session.scalar(select(Standard).where(Standard.id == "STD-001"))
        assert db_std is not None
        assert db_std.severity == "MUST"
        assert db_std.active is True

        db_team = session.scalar(select(Team).where(Team.id == "A"))
        assert db_team is not None

        db_prop = session.scalar(select(Proposal).where(Proposal.id == "DEC-001"))
        assert db_prop is not None
        assert db_prop.options == ["Alt 1", "Alt 2"]

        db_dec = session.scalar(select(Decision).where(Decision.id == "DEC-100"))
        assert db_dec is not None
        assert db_dec.alternatives[0].option == "Mongo"

        db_audit = session.scalar(select(AuditLog).where(AuditLog.id == "AUDIT-100"))
        assert db_audit is not None and db_audit.alignment_score == 95.0

        db_task = session.scalar(select(RoadmapTask).where(RoadmapTask.id == "P1-01"))
        assert db_task is not None and db_task.status == "DONE"

        db_audit_dec = session.scalar(
            select(AuditDecision).where(
                AuditDecision.audit_id == "AUDIT-100",
                AuditDecision.decision_id == "DEC-100",
            )
        )
        assert db_audit_dec is not None and db_audit_dec.status == "RESOLVED"


def test_foreign_key_enforcement():
    session = db_manager.get_session("cm_fk")
    try:
        invalid_proposal = Proposal(
            id="prop_bad",
            project_id="non_existent_project",
            topic="Fail Topic",
            description="Should fail constraint",
            options=["A", "B"],
        )
        session.add(invalid_proposal)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    finally:
        session.close()
