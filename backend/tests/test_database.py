
from unittest.mock import MagicMock

import pytest

from backend.app.core import database


def test_get_db_closes_session(monkeypatch):
    """The database dependency must close its session after use."""

    mock_session = MagicMock()

    monkeypatch.setattr(
        database,
        "SessionLocal",
        lambda: mock_session,
    )

    db_generator = database.get_db()

    # Start the generator and receive the session.
    session = next(db_generator)

    assert session is mock_session

    # Finish the generator, triggering its finally block.
    db_generator.close()

    mock_session.close.assert_called_once()


def test_close_database_connections(monkeypatch):
    """The shutdown function must dispose of the database engine."""

    mock_engine = MagicMock()

    monkeypatch.setattr(
        database,
        "engine",
        mock_engine,
    )

    database.close_database_connections()

    mock_engine.dispose.assert_called_once()


def test_verify_database_connection_success(monkeypatch):
    """A successful SELECT 1 should not raise an exception."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.connect.return_value.__enter__.return_value

    monkeypatch.setattr(
        database,
        "engine",
        mock_engine,
    )

    database.verify_database_connection()

    mock_engine.connect.assert_called_once()
    mock_connection.execute.assert_called_once()


def test_verify_database_connection_failure(monkeypatch):
    """A connection failure must raise a clear RuntimeError."""

    mock_engine = MagicMock()

    mock_engine.connect.side_effect = Exception(
        "Simulated database connection failure"
    )

    monkeypatch.setattr(
        database,
        "engine",
        mock_engine,
    )

    with pytest.raises(
        RuntimeError,
        match="Unable to connect to the configured database.",
    ) as error:

        database.verify_database_connection()

    assert error.value.__cause__ is not None
