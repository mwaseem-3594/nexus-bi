
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import (
    DATABASE_URL,
    ensure_storage_directories,
)


# --------------------------------------------------
# STORAGE INITIALIZATION
# --------------------------------------------------

ensure_storage_directories()


# --------------------------------------------------
# DATABASE ENGINE CONFIGURATION
# --------------------------------------------------

database_url = make_url(DATABASE_URL)

database_type = database_url.get_backend_name()

connect_args = {}

# SQLite-specific connection settings.
if database_type == "sqlite":
    connect_args = {
        "check_same_thread": False,
    }


# Create database engine.
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)


# --------------------------------------------------
# SQLITE FOREIGN KEY SUPPORT
# --------------------------------------------------

# Enable foreign keys only when using SQLite.
if database_type == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(
        dbapi_connection,
        connection_record,
    ):
        cursor = dbapi_connection.cursor()

        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


# --------------------------------------------------
# DATABASE SESSION CONFIGURATION
# --------------------------------------------------

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


# --------------------------------------------------
# SQLALCHEMY BASE MODEL
# --------------------------------------------------

class Base(DeclarativeBase):
    pass


# --------------------------------------------------
# DATABASE DEPENDENCY
# --------------------------------------------------

def get_db() -> Generator[Session, None, None]:
    """Provide a database session to API routes."""

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------
# DATABASE ENGINE SHUTDOWN
# --------------------------------------------------

def close_database_connections() -> None:
    """Release pooled database connections during application shutdown."""

    engine.dispose()


# --------------------------------------------------
# DATABASE CONNECTIVITY CHECK
# --------------------------------------------------

def verify_database_connection() -> None:
    """
    Verify that the configured database is reachable.

    Executes a lightweight query without modifying data.
    """

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except Exception as exc:
        raise RuntimeError(
            "Unable to connect to the configured database."
        ) from exc
