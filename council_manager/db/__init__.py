"""
Database Connection and ORM Access Package.

Exposes the global DatabaseManager, SQLite ORM model schemas, and optional
CSV import/export migration helpers.
"""

from council_manager.db.session import db_manager, DatabaseManager
from council_manager.db.models import (
    Base,
    Project,
    Team,
    Standard,
    Proposal,
    Decision,
    Alternative,
    AuditLog,
    AuditDecision,
    RoadmapTask,
)
from council_manager.db.migration import (
    COUNCIL_TEMPLATES,
    import_csv_to_db,
    export_db_to_csv,
)

__all__ = [
    "db_manager",
    "DatabaseManager",
    "Base",
    "Project",
    "Team",
    "Standard",
    "Proposal",
    "Decision",
    "Alternative",
    "AuditLog",
    "AuditDecision",
    "RoadmapTask",
    "COUNCIL_TEMPLATES",
    "import_csv_to_db",
    "export_db_to_csv",
]
