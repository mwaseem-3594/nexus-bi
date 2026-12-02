
"""add refresh token family id

Revision ID: 374de350f94a
Revises: 7910fd8cf1c3
"""

from typing import Sequence, Union
from uuid import uuid4

from alembic import op
import sqlalchemy as sa


revision: str = "374de350f94a"
down_revision: Union[str, Sequence[str], None] = "7910fd8cf1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Safely add family_id to existing refresh sessions."""

    # 1. Add the column temporarily as nullable.
    op.add_column(
        "refresh_sessions",
        sa.Column("family_id", sa.String(length=36), nullable=True),
    )

    # 2. Give every existing session its own family ID.
    connection = op.get_bind()

    sessions = connection.execute(
        sa.text("SELECT session_id FROM refresh_sessions")
    ).fetchall()

    for session in sessions:
        connection.execute(
            sa.text(
                """
                UPDATE refresh_sessions
                SET family_id = :family_id
                WHERE session_id = :session_id
                """
            ),
            {
                "family_id": str(uuid4()),
                "session_id": session.session_id,
            },
        )

    # 3. Make family_id mandatory.
    with op.batch_alter_table("refresh_sessions") as batch_op:
        batch_op.alter_column(
            "family_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )

    # 4. Create an index for family lookups.
    op.create_index(
        "ix_refresh_sessions_family_id",
        "refresh_sessions",
        ["family_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove family_id."""

    op.drop_index(
        "ix_refresh_sessions_family_id",
        table_name="refresh_sessions",
    )

    op.drop_column("refresh_sessions", "family_id")
