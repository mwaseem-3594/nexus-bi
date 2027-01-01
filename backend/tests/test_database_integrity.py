from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.app.core import database


def test_sqlite_foreign_keys_reject_invalid_references(client):
    """The isolated API database must enforce SQLite foreign keys."""

    session_factory = client.app.state.test_session_local
    db = session_factory()

    try:
        foreign_keys_enabled = db.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one()

        assert foreign_keys_enabled == 1

        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    """
                    INSERT INTO organization_memberships (
                        membership_id,
                        user_id,
                        organization_id,
                        role,
                        created_at
                    )
                    VALUES (
                        'test-membership',
                        'missing-user',
                        'missing-organization',
                        'admin',
                        '2026-01-01 00:00:00'
                    )
                    """
                )
            )
            db.commit()

    finally:
        db.rollback()
        db.close()


def test_fresh_database_migrations_match_models(tmp_path, monkeypatch):
    """All migrations must build a schema matching current models."""

    database_path = tmp_path / "migration_test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    monkeypatch.setattr(database, "DATABASE_URL", database_url)

    project_root = Path(__file__).resolve().parents[2]
    config = Config(str(project_root / "alembic.ini"))

    command.upgrade(config, "head")

    script = ScriptDirectory.from_config(config)
    expected_head = script.get_current_head()

    engine = create_engine(database_url)

    try:
        with engine.connect() as connection:
            actual_revision = MigrationContext.configure(
                connection
            ).get_current_revision()

            assert actual_revision == expected_head

            tables = set(inspect(connection).get_table_names())

            expected_tables = {
                "organizations",
                "datasets",
                "users",
                "organization_memberships",
                "refresh_sessions",
                "analysis_runs",
            }

            assert expected_tables.issubset(tables)

        command.check(config)

    finally:
        engine.dispose()