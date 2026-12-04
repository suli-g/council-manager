"""
Shared pytest fixtures for Council Manager tests.

Isolates settings.database_dir to a per-test temporary directory and disposes
SQLite engines on teardown so Windows WAL file locks are always released.
"""

import pytest
from council_manager.config import settings
from council_manager.db import db_manager


@pytest.fixture(autouse=True)
def isolated_database_dir(tmp_path):
    """Route all DB connections in a test to an isolated temporary directory."""
    original_dir = settings.database_dir
    original_file = settings.db_file
    settings.database_dir = tmp_path
    settings.db_file = "governance.db"
    db_manager.close_all()

    yield tmp_path

    db_manager.close_all()
    settings.database_dir = original_dir
    settings.db_file = original_file
