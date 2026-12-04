import csv
from sqlalchemy import select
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
    export_db_to_csv,
    import_csv_to_db,
)


def test_migration_bidirectional(tmp_path):
    src_csv = tmp_path / "src_csv"
    src_votes = src_csv / "votes"
    src_votes.mkdir(parents=True)

    (src_csv / "teams.csv").write_text(
        "team_id;team_name;count;paradigm_specialty\n"
        "A;Functional Specialists;10;Functional Programming\n",
        encoding="utf-8",
    )
    (src_csv / "standards.csv").write_text(
        "id;category;title;rule;severity;active\n"
        "STD-001;code;Type Annotations;Use explicit Python type hints.;MUST;true\n",
        encoding="utf-8",
    )
    (src_csv / "decisions.csv").write_text(
        "id;date;topic;decision;rationale\n"
        "DEC-001;2026-05-01;Framework Selection;Drop Django;Lightweight approach\n",
        encoding="utf-8",
    )
    (src_csv / "alternatives.csv").write_text(
        "id;decision_id;option;pros;cons\n"
        "ALT-001;DEC-001;Django;Built-in admin;High overhead\n",
        encoding="utf-8",
    )
    (src_csv / "audit_log.csv").write_text(
        "timestamp;audit_id;summary;alignment_score;auditor_team\n"
        "2026-05-07T14:30:00;AUDIT-001;Alignment assessment;85%;F\n",
        encoding="utf-8",
    )
    (src_csv / "audit_decisions.csv").write_text(
        "audit_id;decision_id;status;re_audit_date;notes\n"
        "AUDIT-001;DEC-001;FIXED;2026-05-15;Refactored code\n",
        encoding="utf-8",
    )
    (src_csv / "roadmap.csv").write_text(
        "phase;id;task;status;notes\n"
        "1;P1-01;Initial Setup;DONE;All good\n",
        encoding="utf-8",
    )
    (src_votes / "DEC-001.csv").write_text(
        "voter_id;team_id;vote;rationale\n"
        "V-001;A;Drop Django;Functional is cleaner\n",
        encoding="utf-8",
    )

    import_result = import_csv_to_db("test_project", src_csv)
    assert import_result["imported"]["teams"] == 1
    assert import_result["imported"]["standards"] == 1
    assert import_result["imported"]["decisions"] == 1
    assert import_result["imported"]["roadmap_tasks"] == 1

    with db_manager.session_scope("test_project") as session:
        proj = session.scalar(select(Project).where(Project.id == "test_project"))
        assert proj is not None
        std = session.scalar(select(Standard).where(Standard.id == "STD-001"))
        assert std is not None and std.title == "Type Annotations"
        team = session.scalar(select(Team).where(Team.id == "A"))
        assert team is not None and team.vote_weight == 10
        dec = session.scalar(select(Decision).where(Decision.id == "DEC-001"))
        assert dec is not None and dec.decision == "Drop Django"
        alt = session.scalar(select(Alternative).where(Alternative.id == "ALT-001"))
        assert alt is not None and alt.cons == "High overhead"
        audit = session.scalar(select(AuditLog).where(AuditLog.id == "AUDIT-001"))
        assert audit is not None and audit.alignment_score == 85.0
        audit_dec = session.scalar(
            select(AuditDecision).where(AuditDecision.audit_id == "AUDIT-001")
        )
        assert audit_dec is not None and audit_dec.status == "FIXED"
        prop = session.scalar(select(Proposal).where(Proposal.id == "DEC-001"))
        assert prop is not None and prop.status == "RATIFIED"
        task = session.scalar(select(RoadmapTask).where(RoadmapTask.id == "P1-01"))
        assert task is not None and task.status == "DONE"

    dest_csv = tmp_path / "dest_csv"
    export_result = export_db_to_csv("test_project", dest_csv)
    assert export_result["exported"]["standards"] == 1
    assert export_result["exported"]["decisions"] == 1
    assert (dest_csv / "standards.csv").exists()
    assert (dest_csv / "audit_log.csv").exists()
    assert (dest_csv / "votes" / "DEC-001.csv").exists()

    with open(dest_csv / "standards.csv", "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
        assert len(rows) == 1
        assert rows[0]["id"] == "STD-001"
        assert rows[0]["severity"] == "MUST"
        assert rows[0]["active"] == "true"
