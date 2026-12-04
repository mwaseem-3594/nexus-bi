
"""Create the initial datasets table."""

from alembic import op
import sqlalchemy as sa


revision = "a6b7c8d9e0f1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column(
            "dataset_id",
            sa.String(length=36),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "original_filename",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "stored_filename",
            sa.String(length=255),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "storage_path",
            sa.String(length=500),
            nullable=False,
        ),
        sa.Column(
            "file_type",
            sa.String(length=10),
            nullable=False,
        ),
        sa.Column(
            "file_size_bytes",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "row_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "column_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("datasets")
