import pytest
from sqlalchemy import select, text
from council_manager.config import normalize_project_name
from council_manager.db import Project, db_manager


def test_project_isolation_and_list_projects():
    with db_manager.session_scope("alpha-app") as s1:
        s1.add(Project(id="alpha-app", name="Alpha App"))

    with db_manager.session_scope("Beta Service") as s2:
        p_check = s2.scalar(select(Project).where(Project.id == "alpha-app"))
        assert p_check is None
        s2.add(Project(id="beta_service", name="Beta Service"))

    assert db_manager.list_projects() == ["alpha-app", "beta_service"]


def test_session_scope_rollback_on_exception():
    with pytest.raises(RuntimeError):
        with db_manager.session_scope("rollback_proj") as session:
            session.add(Project(id="rollback_proj", name="Should Rollback"))
            raise RuntimeError("boom")

    with db_manager.session_scope("rollback_proj") as session:
        assert session.scalar(select(Project).where(Project.id == "rollback_proj")) is None


def test_sqlite_wal_mode():
    with db_manager.session_scope("wal_proj") as session:
        result = session.execute(text("PRAGMA journal_mode")).scalar()
        assert result.lower() == "wal"


def test_normalize_project_name():
    assert normalize_project_name("My App!") == "my_app"
    assert normalize_project_name("council-manager") == "council-manager"
    with pytest.raises(ValueError):
        normalize_project_name("!!!")
