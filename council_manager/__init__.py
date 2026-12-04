"""
Council Manager Package.

Deterministic SQLite-backed governance and content-generation standards
MCP server and Antigravity plugin runtime.
"""

from council_manager.config import normalize_project_name, settings, Settings
from council_manager.core.service import CouncilService, council_service

__all__ = [
    "settings",
    "Settings",
    "normalize_project_name",
    "CouncilService",
    "council_service",
]
