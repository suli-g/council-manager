"""
Optional Bidirectional SQLite DB and Semicolon-Delimited CSV Migration Module.

Supports importing/exporting governance tables (teams, standards, decisions,
alternatives, roadmap tasks, audit logs, and proposals/votes) on explicit request.
"""

import csv
from datetime import datetime, date, timezone
from pathlib import Path
from typing import Any
from sqlalchemy import delete, select
from council_manager.config import normalize_project_name
from council_manager.db.session import db_manager
from council_manager.db.models import (
    Alternative,
    AuditDecision,
    AuditLog,
    Decision,
    Project,
    Proposal,
    RoadmapTask,
    Standard,
    Team,
)

COUNCIL_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "software": [
        {
            "id": "A",
            "name": "Functional Specialists",
            "vote_weight": 10,
            "specialty": "Functional Programming (Immutability, Pure Functions, Pipelines)",
        },
        {
            "id": "B",
            "name": "OOP Specialists",
            "vote_weight": 10,
            "specialty": "Object-Oriented Programming (Encapsulation, Polymorphism, Design Patterns)",
        },
        {
            "id": "C",
            "name": "Imperative Specialists",
            "vote_weight": 10,
            "specialty": "Imperative Programming (Explicit State, Procedural logic, Performance)",
        },
        {
            "id": "D",
            "name": "Declarative Specialists",
            "vote_weight": 10,
            "specialty": "Declarative Programming (Logic engines, Config-driven, DSLs)",
        },
        {
            "id": "E",
            "name": "Dynamic Specialists",
            "vote_weight": 10,
            "specialty": "Dynamic Programming (Reflection, Metaprogramming, Rapid Prototyping)",
        },
        {
            "id": "F",
            "name": "Auditors/Project Managers",
            "vote_weight": 10,
            "specialty": "Project Oversight (Requirement Tracking, Quality Assurance, Strategic Alignment)",
        },
        {
            "id": "G",
            "name": "Contrarians",
            "vote_weight": 10,
            "specialty": "Devil's Advocacy (Beginner/Senior Tech Mix, Design Focus, Non-Tech Perspectives)",
        },
    ],
    "education": [
        {
            "id": "A",
            "name": "Pedagogy Specialists",
            "vote_weight": 10,
            "specialty": "Learning theories, student needs, educational psychology",
        },
        {
            "id": "B",
            "name": "Curriculum Setters",
            "vote_weight": 10,
            "specialty": "Subject matter experts, syllabus design, sequencing of topics",
        },
        {
            "id": "C",
            "name": "Assessment Designers",
            "vote_weight": 10,
            "specialty": "Testing, grading rubrics, evaluations, feedback loops",
        },
        {
            "id": "D",
            "name": "Instructional Technology Specialists",
            "vote_weight": 10,
            "specialty": "E-learning, digital tools, educational software integration",
        },
        {
            "id": "E",
            "name": "Student Experience Designers",
            "vote_weight": 10,
            "specialty": "Engagement, accessibility, student feedback, inclusion",
        },
        {
            "id": "F",
            "name": "Program Administrators",
            "vote_weight": 10,
            "specialty": "Resource allocation, scheduling, compliance, quality assurance",
        },
        {
            "id": "G",
            "name": "Contrarians",
            "vote_weight": 10,
            "specialty": "Devil's Advocacy (Student/Parent Mix, Design Focus, Alternative Perspectives)",
        },
    ],
    "marketing": [
        {
            "id": "A",
            "name": "Brand Strategists",
            "vote_weight": 10,
            "specialty": "Brand identity, positioning, market research, brand guidelines",
        },
        {
            "id": "B",
            "name": "Copywriters & Content Creators",
            "vote_weight": 10,
            "specialty": "Messaging, creative writing, storytelling, copy editing",
        },
        {
            "id": "C",
            "name": "Media Buyers & Analysts",
            "vote_weight": 10,
            "specialty": "Ad spend, ROI, channel selection, analytics, performance tracking",
        },
        {
            "id": "D",
            "name": "SEO & Growth Engineers",
            "vote_weight": 10,
            "specialty": "Conversion rate, traffic, search optimization, technical marketing",
        },
        {
            "id": "E",
            "name": "Public Relations Specialists",
            "vote_weight": 10,
            "specialty": "Press, community engagement, influencer relations, outreach",
        },
        {
            "id": "F",
            "name": "Campaign Managers",
            "vote_weight": 10,
            "specialty": "Timelines, budget tracking, execution, quality control",
        },
        {
            "id": "G",
            "name": "Contrarians",
            "vote_weight": 10,
            "specialty": "Devil's Advocacy (Target Audience representatives, consumer feedback, non-traditional ideas)",
        },
    ],
    "general": [
        {
            "id": "A",
            "name": "Strategy & Finance",
            "vote_weight": 10,
            "specialty": "Planning, budgeting, ROI, resource allocation, financial modeling",
        },
        {
            "id": "B",
            "name": "Operations & Execution",
            "vote_weight": 10,
            "specialty": "Process efficiency, delivery, supply chain, execution",
        },
        {
            "id": "C",
            "name": "Customer Experience",
            "vote_weight": 10,
            "specialty": "User feedback, support, retention, customer success",
        },
        {
            "id": "D",
            "name": "Risk & Compliance",
            "vote_weight": 10,
            "specialty": "Legal constraints, policy compliance, risk mitigation",
        },
        {
            "id": "E",
            "name": "Innovation & Research",
            "vote_weight": 10,
            "specialty": "Experimentation, long-term differentiation, prototyping",
        },
        {
            "id": "F",
            "name": "Auditors/Project Managers",
            "vote_weight": 10,
            "specialty": "Milestone tracking, accountability, quality assurance",
        },
        {
            "id": "G",
            "name": "Contrarians",
            "vote_weight": 10,
            "specialty": "Devil's Advocacy (Stakeholder skeptics, edge-case critique, simplicity focus)",
        },
    ],
}


def safe_parse_date(date_str: str) -> date:
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except Exception:
        return datetime.now(timezone.utc).date()


def safe_parse_nullable_date(date_str: str) -> date | None:
    if not date_str or not date_str.strip():
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except Exception:
        return None


def safe_parse_datetime(dt_str: str) -> datetime:
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(dt_str.strip(), fmt)
        except Exception:
            continue
    return datetime.now(timezone.utc).replace(tzinfo=None)


def safe_parse_score(score_str: str) -> float:
    try:
        cleaned = score_str.replace("%", "").strip()
        return float(cleaned)
    except Exception:
        return 100.0


def _parse_bool(value: str | None, default: bool = True) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "y"}


def import_csv_to_db(project_name: str, csv_dir: str | Path) -> dict[str, Any]:
    """Import semicolon-delimited governance CSV files from csv_dir into project SQLite DB."""
    project_id = normalize_project_name(project_name)
    csv_path = Path(csv_dir).resolve()
    if not csv_path.exists() or not csv_path.is_dir():
        raise FileNotFoundError(f"CSV directory not found: {csv_path}")

    counts = {
        "teams": 0,
        "standards": 0,
        "decisions": 0,
        "alternatives": 0,
        "roadmap_tasks": 0,
        "audit_logs": 0,
        "audit_decisions": 0,
        "proposals": 0,
    }

    with db_manager.session_scope(project_id) as session:
        project = session.scalar(select(Project).where(Project.id == project_id))
        if not project:
            project = Project(
                id=project_id,
                name=project_id.replace("_", " ").replace("-", " ").title(),
            )
            session.add(project)
            session.flush()

        # 1. Teams
        teams_csv = csv_path / "teams.csv"
        if teams_csv.exists():
            with open(teams_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    team_id = row["team_id"].strip()
                    if not team_id:
                        continue
                    existing = session.scalar(select(Team).where(Team.id == team_id))
                    weight_str = (row.get("count") or row.get("vote_weight") or "10").strip()
                    if not existing:
                        session.add(
                            Team(
                                id=team_id,
                                name=row["team_name"].strip(),
                                vote_weight=int(weight_str),
                                paradigm_specialty=row["paradigm_specialty"].strip(),
                            )
                        )
                        counts["teams"] += 1

        # 2. Standards
        standards_csv = csv_path / "standards.csv"
        if standards_csv.exists():
            with open(standards_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    std_id = row.get("id", "").strip()
                    if not std_id:
                        continue
                    existing = session.scalar(select(Standard).where(Standard.id == std_id))
                    if not existing:
                        session.add(
                            Standard(
                                id=std_id,
                                project_id=project_id,
                                category=(row.get("category") or "general").strip(),
                                title=row["title"].strip(),
                                rule=row["rule"].strip(),
                                severity=(row.get("severity") or "MUST").strip().upper(),
                                active=_parse_bool(row.get("active"), default=True),
                            )
                        )
                        counts["standards"] += 1

        # 3. Decisions
        decisions_csv = csv_path / "decisions.csv"
        decision_ids: list[str] = []
        if decisions_csv.exists():
            with open(decisions_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    dec_id = row["id"].strip()
                    if not dec_id:
                        continue
                    decision_ids.append(dec_id)
                    existing = session.scalar(select(Decision).where(Decision.id == dec_id))
                    if not existing:
                        session.add(
                            Decision(
                                id=dec_id,
                                project_id=project_id,
                                date=safe_parse_date(row["date"]),
                                topic=row["topic"].strip(),
                                decision=row["decision"].strip(),
                                rationale=row["rationale"].strip(),
                            )
                        )
                        counts["decisions"] += 1

        # 4. Alternatives
        alts_csv = csv_path / "alternatives.csv"
        if alts_csv.exists():
            with open(alts_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    alt_id = row["id"].strip()
                    if not alt_id:
                        continue
                    existing = session.scalar(select(Alternative).where(Alternative.id == alt_id))
                    if not existing:
                        session.add(
                            Alternative(
                                id=alt_id,
                                decision_id=row["decision_id"].strip(),
                                option=row["option"].strip(),
                                pros=row["pros"].strip(),
                                cons=row["cons"].strip(),
                            )
                        )
                        counts["alternatives"] += 1

        # 5. Audit Log (supports audit_log.csv or legacy audits.csv)
        audit_csv = csv_path / "audit_log.csv"
        if not audit_csv.exists():
            audit_csv = csv_path / "audits.csv"
        if audit_csv.exists():
            session.execute(delete(AuditLog).where(AuditLog.project_id == project_id))
            with open(audit_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    audit_id = (row.get("audit_id") or row.get("id") or "").strip()
                    if not audit_id:
                        continue
                    session.add(
                        AuditLog(
                            id=audit_id,
                            project_id=project_id,
                            timestamp=safe_parse_datetime(row["timestamp"]),
                            summary=row["summary"].strip(),
                            alignment_score=safe_parse_score(row["alignment_score"]),
                            auditor_team=(row.get("auditor_team") or "F").strip(),
                        )
                    )
                    counts["audit_logs"] += 1

        # 5b. Audit Decisions
        audit_decs_csv = csv_path / "audit_decisions.csv"
        if audit_decs_csv.exists():
            session.execute(
                delete(AuditDecision).where(AuditDecision.project_id == project_id)
            )
            with open(audit_decs_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    audit_id = row["audit_id"].strip()
                    dec_id = row["decision_id"].strip()
                    if not audit_id or not dec_id:
                        continue
                    session.add(
                        AuditDecision(
                            audit_id=audit_id,
                            decision_id=dec_id,
                            project_id=project_id,
                            status=row["status"].strip(),
                            re_audit_date=safe_parse_nullable_date(
                                row.get("re_audit_date", "")
                            ),
                            notes=row["notes"].strip() if row.get("notes") else None,
                        )
                    )
                    counts["audit_decisions"] += 1

        # 6. Votes & Proposals reconstruction
        for dec_id in decision_ids:
            votes_csv = csv_path / "votes" / f"{dec_id}.csv"
            if votes_csv.exists():
                options_set: set[str] = set()
                alts = session.scalars(
                    select(Alternative).where(Alternative.decision_id == dec_id)
                ).all()
                for alt in alts:
                    options_set.add(alt.option)

                dec = session.scalar(select(Decision).where(Decision.id == dec_id))
                if dec:
                    options_set.add(dec.decision)

                rationales: list[dict[str, Any]] = []
                votes: list[dict[str, Any]] = []
                with open(votes_csv, mode="r", encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f, delimiter=";"):
                        team_id = row.get("team_id", "").strip()
                        voter_id = row.get("voter_id", "").strip() or f"V-{team_id}"
                        vote = row.get("vote", "").strip()
                        rationale = row.get("rationale", "").strip()
                        if vote:
                            options_set.add(vote)
                        votes.append(
                            {
                                "voter_id": voter_id,
                                "team_id": team_id,
                                "vote": vote,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            }
                        )
                        if rationale:
                            rationales.append(
                                {
                                    "team_id": team_id,
                                    "rationale": rationale,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                            )

                existing_prop = session.scalar(
                    select(Proposal).where(Proposal.id == dec_id)
                )
                if not existing_prop:
                    session.add(
                        Proposal(
                            id=dec_id,
                            project_id=project_id,
                            topic=dec.topic if dec else "Imported Topic",
                            description=dec.rationale if dec else "Imported Description",
                            options=sorted(options_set),
                            status="RATIFIED",
                            rationales=rationales,
                            votes=votes,
                        )
                    )
                    counts["proposals"] += 1

        # 7. Roadmap Tasks
        roadmap_csv = csv_path / "roadmap.csv"
        if roadmap_csv.exists():
            session.execute(
                delete(RoadmapTask).where(RoadmapTask.project_id == project_id)
            )
            with open(roadmap_csv, mode="r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    task_id = row.get("id", "").strip()
                    if not task_id:
                        continue
                    session.add(
                        RoadmapTask(
                            id=task_id,
                            project_id=project_id,
                            phase=int((row.get("phase") or "1").strip()),
                            task=row.get("task", "").strip(),
                            status=(row.get("status") or "TODO").strip(),
                            notes=row.get("notes", "").strip() or None,
                        )
                    )
                    counts["roadmap_tasks"] += 1

    return {
        "project_id": project_id,
        "csv_dir": str(csv_path),
        "imported": counts,
    }


def export_db_to_csv(project_name: str, csv_dir: str | Path) -> dict[str, Any]:
    """Export SQLite governance tables to semicolon-delimited CSV files in csv_dir."""
    project_id = normalize_project_name(project_name)
    csv_path = Path(csv_dir).resolve()
    csv_path.mkdir(parents=True, exist_ok=True)
    votes_dir = csv_path / "votes"
    votes_dir.mkdir(parents=True, exist_ok=True)

    counts = {
        "teams": 0,
        "standards": 0,
        "decisions": 0,
        "alternatives": 0,
        "audit_logs": 0,
        "audit_decisions": 0,
        "votes_proposals": 0,
        "roadmap_tasks": 0,
    }

    with db_manager.session_scope(project_id) as session:
        # 1. Teams
        teams = session.scalars(select(Team).order_by(Team.id)).all()
        with open(csv_path / "teams.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["team_id", "team_name", "count", "paradigm_specialty"])
            for t in teams:
                writer.writerow([t.id, t.name, t.vote_weight, t.paradigm_specialty])
        counts["teams"] = len(teams)

        # 2. Standards
        standards = session.scalars(
            select(Standard)
            .where(Standard.project_id == project_id)
            .order_by(Standard.id)
        ).all()
        with open(csv_path / "standards.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["id", "category", "title", "rule", "severity", "active"])
            for s in standards:
                writer.writerow(
                    [s.id, s.category, s.title, s.rule, s.severity, str(s.active).lower()]
                )
        counts["standards"] = len(standards)

        # 3. Decisions & Alternatives
        decisions = session.scalars(
            select(Decision)
            .where(Decision.project_id == project_id)
            .order_by(Decision.id)
        ).all()
        with open(csv_path / "decisions.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["id", "date", "topic", "decision", "rationale"])
            for d in decisions:
                writer.writerow(
                    [d.id, d.date.strftime("%Y-%m-%d"), d.topic, d.decision, d.rationale]
                )
        counts["decisions"] = len(decisions)

        with open(csv_path / "alternatives.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["id", "decision_id", "option", "pros", "cons"])
            for d in decisions:
                for alt in d.alternatives:
                    writer.writerow([alt.id, alt.decision_id, alt.option, alt.pros, alt.cons])
                    counts["alternatives"] += 1

        # 4. Audit Logs
        audits = session.scalars(
            select(AuditLog)
            .where(AuditLog.project_id == project_id)
            .order_by(AuditLog.id)
        ).all()
        with open(csv_path / "audit_log.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(
                ["timestamp", "audit_id", "summary", "alignment_score", "auditor_team"]
            )
            for a in audits:
                writer.writerow(
                    [
                        a.timestamp.strftime("%Y-%m-%dT%H:%M:%S"),
                        a.id,
                        a.summary,
                        f"{int(a.alignment_score)}%",
                        a.auditor_team,
                    ]
                )
        counts["audit_logs"] = len(audits)

        # 4b. Audit Decisions
        audit_decs = session.scalars(
            select(AuditDecision)
            .where(AuditDecision.project_id == project_id)
            .order_by(AuditDecision.audit_id, AuditDecision.decision_id)
        ).all()
        if audit_decs:
            with open(
                csv_path / "audit_decisions.csv", mode="w", encoding="utf-8", newline=""
            ) as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(
                    ["audit_id", "decision_id", "status", "re_audit_date", "notes"]
                )
                for ad in audit_decs:
                    writer.writerow(
                        [
                            ad.audit_id,
                            ad.decision_id,
                            ad.status,
                            ad.re_audit_date.strftime("%Y-%m-%d")
                            if ad.re_audit_date
                            else "",
                            ad.notes or "",
                        ]
                    )
            counts["audit_decisions"] = len(audit_decs)

        # 5. Votes and Manifest
        proposals = session.scalars(
            select(Proposal)
            .where(Proposal.project_id == project_id)
            .order_by(Proposal.id)
        ).all()
        manifest_entries: list[list[str]] = []
        for p in proposals:
            if not p.votes:
                continue
            vote_file = votes_dir / f"{p.id}.csv"
            with open(vote_file, mode="w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["voter_id", "team_id", "vote"])
                for v in p.votes:
                    voter_id = v.get("voter_id", f"V-{v.get('team_id', '')}")
                    writer.writerow([voter_id, v.get("team_id", ""), v.get("vote", "")])
            manifest_entries.append(
                [p.id, p.topic, f"votes/{p.id}.csv", p.created_at.strftime("%Y-%m-%dT%H:%M:%S")]
            )
            counts["votes_proposals"] += 1

        with open(csv_path / "votes_manifest.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["decision_id", "topic", "file_path", "timestamp"])
            for entry in sorted(manifest_entries, key=lambda x: x[0]):
                writer.writerow(entry)

        # 6. Roadmap Tasks
        roadmap_tasks = session.scalars(
            select(RoadmapTask)
            .where(RoadmapTask.project_id == project_id)
            .order_by(RoadmapTask.phase, RoadmapTask.id)
        ).all()
        with open(csv_path / "roadmap.csv", mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["phase", "id", "task", "status", "notes"])
            for task in roadmap_tasks:
                writer.writerow(
                    [task.phase, task.id, task.task, task.status, task.notes or ""]
                )
        counts["roadmap_tasks"] = len(roadmap_tasks)

    return {
        "project_id": project_id,
        "csv_dir": str(csv_path),
        "exported": counts,
    }
