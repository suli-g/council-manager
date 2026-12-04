"""
Core Governance Service Layer.

Provides deterministic SQLite-backed CRUD and workflow transitions for
projects, teams, content-generation standards, proposals, deliberations,
human-gated ratifications, decisions, roadmap tasks, and optional CSV migration.
"""

from datetime import date, datetime, timezone
from pathlib import Path
import re
from typing import Any
from sqlalchemy import delete, select
from council_manager.config import normalize_project_name, settings
from council_manager.core.context_pipeline import (
    ContextPipeline,
    DecisionsFilter,
    RoadmapFilter,
    StandardsFilter,
    TeamsFilter,
)
from council_manager.core.gatekeeper import gatekeeper
from council_manager.db import (
    Alternative,
    COUNCIL_TEMPLATES,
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

VALID_SEVERITIES = {"MUST", "SHOULD", "MAY"}
VALID_DELIBERATION_MODES = {"single_agent", "multi_agent"}
VALID_ROADMAP_STATUSES = {"TODO", "IN_PROGRESS", "DONE", "BLOCKED", "DEFERRED"}


def _serialize_standard(std: Standard) -> dict[str, Any]:
    return {
        "id": std.id,
        "project_id": std.project_id,
        "category": std.category,
        "title": std.title,
        "rule": std.rule,
        "severity": std.severity,
        "active": std.active,
        "created_at": std.created_at.isoformat() if std.created_at else None,
    }


def _serialize_proposal(prop: Proposal) -> dict[str, Any]:
    return {
        "id": prop.id,
        "project_id": prop.project_id,
        "topic": prop.topic,
        "description": prop.description,
        "options": list(prop.options or []),
        "status": prop.status,
        "rationales": list(prop.rationales or []),
        "votes": list(prop.votes or []),
        "created_at": prop.created_at.isoformat() if prop.created_at else None,
        "updated_at": prop.updated_at.isoformat() if prop.updated_at else None,
    }


def _serialize_roadmap_task(task: RoadmapTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "phase": task.phase,
        "task": task.task,
        "status": task.status,
        "notes": task.notes,
    }


class CouncilService:
    """Deterministic governance operations over per-project SQLite databases."""

    def _project_db_exists(self, project_name: str | Path) -> bool:
        slug = normalize_project_name(project_name)
        return (settings.resolved_database_dir / slug / settings.db_file).exists()

    def _require_project(self, session, project_id: str) -> Project:
        project = session.scalar(select(Project).where(Project.id == project_id))
        if not project:
            raise ValueError(
                f"Project '{project_id}' is not initialized. Call init_project('{project_id}') first."
            )
        return project

    def list_projects(self) -> list[str]:
        return db_manager.list_projects()

    def init_project(
        self,
        project_name: str,
        template: str = "software",
        custom_teams: list[dict[str, Any]] | None = None,
        standards: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        template_key = template.lower()
        if custom_teams is None and template_key not in COUNCIL_TEMPLATES:
            raise ValueError(
                f"Unknown template '{template}'. Choose from: {sorted(COUNCIL_TEMPLATES.keys())}"
            )

        teams_spec = (
            custom_teams if custom_teams is not None else COUNCIL_TEMPLATES[template_key]
        )

        with db_manager.session_scope(project_id) as session:
            project = session.scalar(select(Project).where(Project.id == project_id))
            if not project:
                project = Project(
                    id=project_id,
                    name=project_id.replace("_", " ").replace("-", " ").title(),
                )
                session.add(project)
                session.flush()

            for spec in teams_spec:
                team_id = str(spec["id"]).strip()
                specialty = (
                    spec.get("paradigm_specialty") or spec.get("specialty") or ""
                ).strip()
                weight = int(spec.get("vote_weight", spec.get("count", 10)))
                existing_team = session.scalar(select(Team).where(Team.id == team_id))
                if existing_team:
                    existing_team.name = spec["name"].strip()
                    existing_team.paradigm_specialty = specialty
                    existing_team.vote_weight = weight
                else:
                    session.add(
                        Team(
                            id=team_id,
                            name=spec["name"].strip(),
                            vote_weight=weight,
                            paradigm_specialty=specialty,
                        )
                    )

            standards_added = 0
            if standards:
                for idx, std_spec in enumerate(standards, start=1):
                    std_id = (std_spec.get("id") or f"STD-{idx:03d}").strip()
                    severity = str(std_spec.get("severity", "MUST")).strip().upper()
                    if severity not in VALID_SEVERITIES:
                        raise ValueError(
                            f"Invalid severity '{severity}'. Must be one of {sorted(VALID_SEVERITIES)}."
                        )
                    existing_std = session.scalar(
                        select(Standard).where(Standard.id == std_id)
                    )
                    if not existing_std:
                        session.add(
                            Standard(
                                id=std_id,
                                project_id=project_id,
                                category=str(std_spec.get("category", "general")).strip(),
                                title=str(std_spec["title"]).strip(),
                                rule=str(std_spec["rule"]).strip(),
                                severity=severity,
                                active=bool(std_spec.get("active", True)),
                            )
                        )
                        standards_added += 1

            session.flush()
            total_teams = len(session.scalars(select(Team)).all())
            total_standards = len(
                session.scalars(
                    select(Standard).where(
                        Standard.project_id == project_id, Standard.active.is_(True)
                    )
                ).all()
            )

        return {
            "project_id": project_id,
            "template": "custom" if custom_teams is not None else template_key,
            "teams_count": total_teams,
            "standards_added": standards_added,
            "active_standards_count": total_standards,
            "db_path": str(db_manager.get_db_path(project_id)),
        }

    def get_context(self, project_name: str, decision_limit: int = 10) -> str:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            return (
                f"Project '{project_id}' is not initialized. "
                f"Ask the user if they want to run init_project(project_name='{project_id}')."
            )

        pipeline = ContextPipeline(
            [
                StandardsFilter(),
                TeamsFilter(),
                DecisionsFilter(limit=decision_limit),
                RoadmapFilter(),
            ]
        )
        return pipeline.execute(project_id)

    def list_teams(self, project_name: str) -> list[dict[str, Any]]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")
        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            teams = session.scalars(select(Team).order_by(Team.id)).all()
            return [
                {
                    "id": t.id,
                    "name": t.name,
                    "vote_weight": t.vote_weight,
                    "paradigm_specialty": t.paradigm_specialty,
                }
                for t in teams
            ]

    def upsert_team(
        self,
        project_name: str,
        team_id: str,
        name: str,
        paradigm_specialty: str,
        vote_weight: int = 10,
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")
        tid = team_id.strip()
        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            team = session.scalar(select(Team).where(Team.id == tid))
            if team:
                team.name = name.strip()
                team.paradigm_specialty = paradigm_specialty.strip()
                team.vote_weight = int(vote_weight)
            else:
                team = Team(
                    id=tid,
                    name=name.strip(),
                    paradigm_specialty=paradigm_specialty.strip(),
                    vote_weight=int(vote_weight),
                )
                session.add(team)
            session.flush()
            return {
                "id": team.id,
                "name": team.name,
                "vote_weight": team.vote_weight,
                "paradigm_specialty": team.paradigm_specialty,
            }

    def add_standard(
        self,
        project_name: str,
        title: str,
        rule: str,
        category: str = "general",
        severity: str = "MUST",
        standard_id: str | None = None,
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        sev = severity.strip().upper()
        if sev not in VALID_SEVERITIES:
            raise ValueError(
                f"Invalid severity '{severity}'. Must be one of {sorted(VALID_SEVERITIES)}."
            )
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            if standard_id:
                std_id = standard_id.strip()
                if session.scalar(select(Standard).where(Standard.id == std_id)):
                    raise ValueError(f"Standard '{std_id}' already exists.")
            else:
                existing_ids = session.scalars(select(Standard.id)).all()
                max_num = 0
                for sid in existing_ids:
                    match = re.fullmatch(r"STD-(\d+)", sid.strip(), re.IGNORECASE)
                    if match:
                        max_num = max(max_num, int(match.group(1)))
                std_id = f"STD-{max_num + 1:03d}"

            std = Standard(
                id=std_id,
                project_id=project_id,
                category=category.strip() or "general",
                title=title.strip(),
                rule=rule.strip(),
                severity=sev,
                active=True,
            )
            session.add(std)
            session.flush()
            return _serialize_standard(std)

    def list_standards(
        self,
        project_name: str,
        category: str | None = None,
        active_only: bool = True,
    ) -> list[dict[str, Any]]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            stmt = select(Standard).where(Standard.project_id == project_id)
            if active_only:
                stmt = stmt.where(Standard.active.is_(True))
            if category:
                stmt = stmt.where(Standard.category == category.strip())
            stmt = stmt.order_by(Standard.id)
            standards = session.scalars(stmt).all()
            return [_serialize_standard(s) for s in standards]

    def remove_standard(self, project_name: str, standard_id: str) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            std = session.scalar(
                select(Standard).where(
                    Standard.id == standard_id.strip(),
                    Standard.project_id == project_id,
                )
            )
            if not std:
                raise ValueError(
                    f"Standard '{standard_id}' not found in project '{project_id}'."
                )
            std.active = False
            session.flush()
            return _serialize_standard(std)

    def create_proposal(
        self,
        project_name: str,
        topic: str,
        description: str,
        options: list[str],
        proposal_id: str | None = None,
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        cleaned_options = [opt.strip() for opt in options if opt and opt.strip()]
        if len(cleaned_options) < 2:
            raise ValueError(
                "A proposal must provide at least 2 distinct non-empty options (including a Contrarian alternative)."
            )
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            if proposal_id:
                prop_id = proposal_id.strip()
                if session.scalar(select(Proposal).where(Proposal.id == prop_id)):
                    raise ValueError(f"Proposal '{prop_id}' already exists.")
            else:
                existing_prop_ids = session.scalars(select(Proposal.id)).all()
                existing_dec_ids = session.scalars(select(Decision.id)).all()
                max_num = 0
                for eid in (*existing_prop_ids, *existing_dec_ids):
                    match = re.fullmatch(r"DEC-(\d+)", str(eid).strip(), re.IGNORECASE)
                    if match:
                        max_num = max(max_num, int(match.group(1)))
                prop_id = f"DEC-{max_num + 1:03d}"

            proposal = Proposal(
                id=prop_id,
                project_id=project_id,
                topic=topic.strip(),
                description=description.strip(),
                options=cleaned_options,
                status="DELIBERATION_PENDING",
                rationales=[],
                votes=[],
            )
            session.add(proposal)
            session.flush()
            return _serialize_proposal(proposal)

    def record_deliberation(
        self,
        project_name: str,
        proposal_id: str,
        rationales: list[dict[str, Any]],
        votes: list[dict[str, Any]] | None = None,
        mode: str = "single_agent",
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        if mode not in VALID_DELIBERATION_MODES:
            raise ValueError(
                f"Invalid mode '{mode}'. Must be one of {sorted(VALID_DELIBERATION_MODES)}."
            )
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        now_iso = datetime.now(timezone.utc).isoformat()
        normalized_rationales = []
        for entry in rationales:
            item = dict(entry)
            item.setdefault("mode", mode)
            item.setdefault("timestamp", now_iso)
            normalized_rationales.append(item)

        normalized_votes = []
        for entry in votes or []:
            item = dict(entry)
            if "team_id" in item and not item.get("voter_id"):
                item["voter_id"] = f"V-{item['team_id']}"
            item.setdefault("mode", mode)
            item.setdefault("timestamp", now_iso)
            normalized_votes.append(item)

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            proposal = session.scalar(
                select(Proposal).where(
                    Proposal.id == proposal_id.strip(),
                    Proposal.project_id == project_id,
                )
            )
            if not proposal:
                raise ValueError(f"Proposal '{proposal_id}' not found.")

            proposal.rationales = normalized_rationales
            proposal.votes = normalized_votes
            proposal.status = "RATIFICATION_PENDING"
            session.flush()
            result = _serialize_proposal(proposal)
            result["mode"] = mode
            return result

    def ratify_proposal(
        self,
        project_name: str,
        proposal_id: str,
        decision_option: str,
        rationale: str | None = None,
        roadmap_task_id: str | None = None,
        human_ratified: bool = False,
        verification_token: str | None = None,
    ) -> dict[str, Any]:
        gatekeeper.verify_ratification_authority(
            proposal_id=proposal_id,
            human_ratified=human_ratified,
            verification_token=verification_token,
        )

        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            proposal = session.scalar(
                select(Proposal).where(
                    Proposal.id == proposal_id.strip(),
                    Proposal.project_id == project_id,
                )
            )
            if not proposal:
                raise ValueError(f"Proposal '{proposal_id}' not found.")

            if decision_option not in proposal.options:
                raise ValueError(
                    f"Option '{decision_option}' not found in proposal options: {proposal.options}"
                )

            proposal.status = "RATIFIED"

            existing_dec = session.scalar(
                select(Decision).where(Decision.id == proposal.id)
            )
            if existing_dec:
                session.delete(existing_dec)
                session.flush()

            decision = Decision(
                id=proposal.id,
                project_id=project_id,
                date=date.today(),
                topic=proposal.topic,
                decision=decision_option,
                rationale=(rationale or proposal.description).strip(),
            )
            session.add(decision)
            session.flush()

            session.execute(
                delete(Alternative).where(Alternative.decision_id == proposal.id)
            )

            digits = "".join(filter(str.isdigit, proposal.id))
            alt_prefix = digits if digits else proposal.id
            alt_count = 1
            for opt in proposal.options:
                if opt != decision_option:
                    session.add(
                        Alternative(
                            id=f"ALT-{alt_prefix}{alt_count}",
                            decision_id=proposal.id,
                            option=opt,
                            pros="Identified during council deliberation",
                            cons="Not selected by human ratification",
                        )
                    )
                    alt_count += 1

            if roadmap_task_id:
                task = session.scalar(
                    select(RoadmapTask).where(
                        RoadmapTask.id == roadmap_task_id.strip(),
                        RoadmapTask.project_id == project_id,
                    )
                )
                if not task:
                    raise ValueError(
                        f"Roadmap task '{roadmap_task_id}' not found in project '{project_id}'."
                    )
                task.status = "DONE"

            session.flush()
            return {
                "proposal_id": proposal.id,
                "project_id": project_id,
                "status": proposal.status,
                "decision": decision_option,
                "rationale": decision.rationale,
                "alternatives_recorded": alt_count - 1,
                "roadmap_task_updated": roadmap_task_id,
            }

    def list_proposals(
        self, project_name: str, status: str | None = None
    ) -> list[dict[str, Any]]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            stmt = select(Proposal).where(Proposal.project_id == project_id)
            if status:
                stmt = stmt.where(Proposal.status == status.strip())
            stmt = stmt.order_by(Proposal.created_at.desc(), Proposal.id.desc())
            proposals = session.scalars(stmt).all()
            return [_serialize_proposal(p) for p in proposals]

    def get_proposal(self, project_name: str, proposal_id: str) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            proposal = session.scalar(
                select(Proposal).where(
                    Proposal.id == proposal_id.strip(),
                    Proposal.project_id == project_id,
                )
            )
            if not proposal:
                raise ValueError(f"Proposal '{proposal_id}' not found.")
            return _serialize_proposal(proposal)

    def list_decisions(self, project_name: str) -> list[dict[str, Any]]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            decisions = session.scalars(
                select(Decision)
                .where(Decision.project_id == project_id)
                .order_by(Decision.id)
            ).all()
            return [
                {
                    "id": d.id,
                    "project_id": d.project_id,
                    "date": d.date.isoformat() if d.date else None,
                    "topic": d.topic,
                    "decision": d.decision,
                    "rationale": d.rationale,
                    "alternatives": [
                        {
                            "id": a.id,
                            "option": a.option,
                            "pros": a.pros,
                            "cons": a.cons,
                        }
                        for a in d.alternatives
                    ],
                }
                for d in decisions
            ]

    def list_roadmap(self, project_name: str) -> list[dict[str, Any]]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            tasks = session.scalars(
                select(RoadmapTask)
                .where(RoadmapTask.project_id == project_id)
                .order_by(RoadmapTask.phase, RoadmapTask.id)
            ).all()
            return [_serialize_roadmap_task(t) for t in tasks]

    def update_roadmap(
        self,
        project_name: str,
        task_id: str | None = None,
        status: str | None = None,
        phase: int | None = None,
        task: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        norm_status = status.strip().upper() if status else None
        if norm_status and norm_status not in VALID_ROADMAP_STATUSES:
            raise ValueError(
                f"Invalid status '{status}'. Must be one of {sorted(VALID_ROADMAP_STATUSES)}."
            )
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")

        gatekeeper.verify_roadmap_update_authority(task_id or "NEW", norm_status or "")

        with db_manager.session_scope(project_id) as session:
            self._require_project(session, project_id)
            existing = (
                session.scalar(
                    select(RoadmapTask).where(
                        RoadmapTask.id == task_id.strip(),
                        RoadmapTask.project_id == project_id,
                    )
                )
                if task_id
                else None
            )

            if existing:
                if norm_status:
                    existing.status = norm_status
                if phase is not None:
                    existing.phase = int(phase)
                if task is not None:
                    existing.task = task.strip()
                if notes is not None:
                    existing.notes = notes.strip()
                session.flush()
                return _serialize_roadmap_task(existing)

            if not task or not task.strip():
                raise ValueError(
                    "Task description ('task') is required when creating a new roadmap task."
                )

            task_phase = int(phase) if phase is not None else 1
            if task_id and task_id.strip():
                new_id = task_id.strip()
            else:
                phase_tasks = session.scalars(
                    select(RoadmapTask.id).where(
                        RoadmapTask.project_id == project_id,
                        RoadmapTask.phase == task_phase,
                    )
                ).all()
                max_seq = 0
                for pid in phase_tasks:
                    match = re.fullmatch(rf"P{task_phase}-(\d+)", pid.strip())
                    if match:
                        max_seq = max(max_seq, int(match.group(1)))
                new_id = f"P{task_phase}-{max_seq + 1:02d}"

            new_task = RoadmapTask(
                id=new_id,
                project_id=project_id,
                phase=task_phase,
                task=task.strip(),
                status=norm_status or "TODO",
                notes=notes.strip() if notes else None,
            )
            session.add(new_task)
            session.flush()
            return _serialize_roadmap_task(new_task)

    def import_csv(self, project_name: str, csv_dir: str) -> dict[str, Any]:
        return import_csv_to_db(project_name, csv_dir)

    def export_csv(self, project_name: str, csv_dir: str) -> dict[str, Any]:
        project_id = normalize_project_name(project_name)
        if not self._project_db_exists(project_id):
            raise ValueError(f"Project '{project_id}' is not initialized.")
        return export_db_to_csv(project_id, csv_dir)


council_service = CouncilService()
