"""
Pipe-and-Filter Context Compaction Pipeline.

Constructs structured, token-optimized context blocks summarizing active
content standards, specialist teams, recent ratified decisions, and roadmap tasks.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List
from sqlalchemy import select
from council_manager.db import db_manager
from council_manager.db.models import Decision, RoadmapTask, Standard, Team

_SEVERITY_ORDER = {"MUST": 0, "SHOULD": 1, "MAY": 2}


class BaseContextFilter(ABC):
    """Abstract base class representing a filter stage in the Pipe-and-Filter architecture."""

    @abstractmethod
    def process(self, context: Dict[str, Any], project_name: str | Path) -> Dict[str, Any]:
        pass


class StandardsFilter(BaseContextFilter):
    """Filter that extracts and formats active content-generation standards."""

    def process(self, context: Dict[str, Any], project_name: str | Path) -> Dict[str, Any]:
        with db_manager.session_scope(project_name) as session:
            standards = list(
                session.scalars(
                    select(Standard).where(Standard.active.is_(True))
                ).all()
            )
            if standards:
                standards.sort(
                    key=lambda s: (
                        _SEVERITY_ORDER.get(s.severity.upper(), 99),
                        s.category.lower(),
                        s.id,
                    )
                )
                lines = ["### Active Content Standards"]
                for s in standards:
                    lines.append(
                        f"- **[{s.severity}] [{s.category}] {s.id} — {s.title}**: {s.rule}"
                    )
                context["standards_context"] = "\n".join(lines)
        return context


class TeamsFilter(BaseContextFilter):
    """Filter that extracts and formats active team personas."""

    def process(self, context: Dict[str, Any], project_name: str | Path) -> Dict[str, Any]:
        with db_manager.session_scope(project_name) as session:
            teams = list(session.scalars(select(Team).order_by(Team.id)).all())
            if teams:
                lines = ["### Active Specialist Teams"]
                for t in teams:
                    lines.append(
                        f"- Team {t.id} ({t.name}, weight {t.vote_weight}): {t.paradigm_specialty}"
                    )
                context["teams_context"] = "\n".join(lines)
        return context


class DecisionsFilter(BaseContextFilter):
    """Filter that extracts and compacts historical ratified decisions."""

    def __init__(self, limit: int = 5):
        self.limit = limit

    def process(self, context: Dict[str, Any], project_name: str | Path) -> Dict[str, Any]:
        with db_manager.session_scope(project_name) as session:
            decisions = list(
                session.scalars(
                    select(Decision).order_by(Decision.id.desc()).limit(self.limit)
                ).all()
            )
            if decisions:
                lines = ["### Recent Ratified Decisions"]
                for d in reversed(decisions):
                    lines.append(f"- **{d.id}**: {d.topic} (Decision: {d.decision})")
                context["decisions_context"] = "\n".join(lines)
        return context


class RoadmapFilter(BaseContextFilter):
    """Filter that extracts and summarizes current roadmap statuses."""

    def process(self, context: Dict[str, Any], project_name: str | Path) -> Dict[str, Any]:
        with db_manager.session_scope(project_name) as session:
            tasks = list(
                session.scalars(
                    select(RoadmapTask).order_by(RoadmapTask.phase, RoadmapTask.id)
                ).all()
            )
            if tasks:
                lines = ["### Roadmap Status Summary"]
                done_count = sum(1 for t in tasks if t.status == "DONE")
                total_count = len(tasks)
                percent = int((done_count / total_count) * 100) if total_count > 0 else 0
                lines.append(
                    f"Overall Progress: {percent}% ({done_count}/{total_count} tasks completed)"
                )

                open_tasks = [
                    t for t in tasks if t.status not in ("DONE", "DEFERRED")
                ]
                if open_tasks:
                    lines.append("Open Tasks:")
                    for t in open_tasks[:5]:
                        lines.append(f"  - [{t.status}] {t.id}: {t.task}")
                    if len(open_tasks) > 5:
                        lines.append(
                            f"  - ... and {len(open_tasks) - 5} more open tasks."
                        )
                context["roadmap_context"] = "\n".join(lines)
        return context


class ContextPipeline:
    """Orchestrates the Pipe-and-Filter execution context collection."""

    def __init__(self, filters: List[BaseContextFilter] | None = None):
        self.filters = filters or []

    def add_filter(self, context_filter: BaseContextFilter):
        self.filters.append(context_filter)

    def execute(self, project_name: str | Path) -> str:
        context: Dict[str, Any] = {}
        for f in self.filters:
            context = f.process(context, project_name)

        blocks = []
        for key in (
            "standards_context",
            "teams_context",
            "decisions_context",
            "roadmap_context",
        ):
            if key in context:
                blocks.append(context[key])

        return "\n\n".join(blocks)
