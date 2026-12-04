"""
Database Session Lifecycle and Engine Connection Pool Manager.

Routes each logical project_name to an isolated SQLite database under
settings.resolved_database_dir/<project_name>/governance.db and enforces
SQLite foreign-key and WAL mode pragmas.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from council_manager.config import settings, normalize_project_name
from council_manager.db.models import Base


class DatabaseManager:
    def __init__(self):
        self._engines = {}
        self._sessionmakers = {}

    def get_db_path(self, project_name: str | Path) -> Path:
        slug = normalize_project_name(project_name)
        db_dir = settings.resolved_database_dir / slug
        db_dir.mkdir(parents=True, exist_ok=True)
        return db_dir / settings.db_file

    def get_engine(self, project_name: str | Path):
        db_path = self.get_db_path(project_name)
        db_url = f"sqlite:///{db_path}"

        if db_url not in self._engines:
            engine = create_engine(db_url, connect_args={"check_same_thread": False})

            @event.listens_for(engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.close()

            Base.metadata.create_all(engine)

            self._engines[db_url] = engine
            self._sessionmakers[db_url] = sessionmaker(
                bind=engine,
                autoflush=False,
                autocommit=False,
            )

        return self._engines[db_url]

    def get_session(self, project_name: str | Path) -> Session:
        """Get a raw Session instance for the target project."""
        self.get_engine(project_name)
        db_path = self.get_db_path(project_name)
        db_url = f"sqlite:///{db_path}"
        return self._sessionmakers[db_url]()

    @contextmanager
    def session_scope(self, project_name: str | Path) -> Generator[Session, None, None]:
        """Context manager for safe transactional session handling."""
        session = self.get_session(project_name)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def list_projects(self) -> list[str]:
        """Return sorted project folder names that contain a governance DB."""
        root = settings.resolved_database_dir
        if not root.exists():
            return []
        projects = [
            entry.name
            for entry in root.iterdir()
            if entry.is_dir() and (entry / settings.db_file).exists()
        ]
        return sorted(projects)

    def close_all(self):
        """Dispose all engines and clear caches. Releases file locks on Windows."""
        for engine in self._engines.values():
            engine.dispose()
        self._engines.clear()
        self._sessionmakers.clear()


db_manager = DatabaseManager()
