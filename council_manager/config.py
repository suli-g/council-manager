"""
Configuration and Environment Settings Module.

Defines Pydantic BaseSettings loading from environment variables or .env file
for database routing and project-name normalization.
"""

from pathlib import Path
import re
from pydantic import Field, AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_file: str = "governance.db"
    database_dir: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("council_database_dir", "database_dir", "db_dir"),
    )
    debug: bool = False

    @property
    def resolved_database_dir(self) -> Path:
        if self.database_dir is not None:
            return self.database_dir.resolve()
        return (Path.home() / ".council_manager" / "databases").resolve()


def normalize_project_name(project_name: str | Path) -> str:
    """Normalize a project name or workspace path into a safe directory slug."""
    if isinstance(project_name, Path):
        raw = project_name.name or project_name.resolve().name
    else:
        raw_str = str(project_name).strip()
        if "/" in raw_str or "\\" in raw_str or raw_str in (".", ".."):
            p = Path(raw_str)
            raw = p.name or p.resolve().name
        else:
            raw = raw_str

    slug = re.sub(r"[^a-z0-9_-]", "_", raw.lower())
    slug = re.sub(r"_+", "_", slug).strip("_")
    if not slug:
        raise ValueError(f"Invalid project name: '{project_name}'")
    return slug


settings = Settings()
