"""
Active Team and Specialist Agent Registry.

Manages query lookups for registered specialist personas and vote weights
from the project's SQLite database.
"""

from pathlib import Path
from typing import List, Optional
from sqlalchemy import select
from council_manager.db import db_manager, Team


class AgentRegistry:
    def get_teams(self, project_name: str | Path) -> List[Team]:
        """Fetch all active teams registered in the project's SQLite database."""
        with db_manager.session_scope(project_name) as session:
            teams = list(session.scalars(select(Team).order_by(Team.id)).all())
            session.expunge_all()
            return teams

    def get_team(self, project_name: str | Path, team_id: str) -> Optional[Team]:
        """Fetch a specific team's configuration by ID."""
        with db_manager.session_scope(project_name) as session:
            team = session.scalar(select(Team).where(Team.id == team_id))
            if team is not None:
                session.expunge(team)
            return team


agent_registry = AgentRegistry()
