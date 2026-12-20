
"""Add dataset integrity constraints."""

from typing import Sequence, Union

from alembic import op


revision: str = "660386746ed5"
down_revision: Union[str, Sequence[str], None] = "374de350f94a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CONSTRAINTS = [
    (
        "ck_datasets_file_size_nonnegative",
        "file_size_bytes >= 0",
    ),
    (
        "ck_datasets_row_count_nonnegative",
        "row_count IS NULL OR row_count >= 0",
    ),
    (
        "ck_datasets_column_count_nonnegative",
        "column_count IS NULL OR column_count >= 0",
    ),
    (
        "ck_datasets_file_type",
        "file_type IN ('csv', 'xlsx')",
    ),
]


def upgrade() -> None:
    """Add database-level dataset integrity constraints."""

    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table(
            "datasets",
            recreate="always",
        ) as batch_op:
            for name, condition in CONSTRAINTS:
                batch_op.create_check_constraint(
                    name,
                    condition,
                )
    else:
        for name, condition in CONSTRAINTS:
            op.create_check_constraint(
                name,
                "datasets",
                condition,
            )


def downgrade() -> None:
    """Remove dataset integrity constraints."""

    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table(
            "datasets",
            recreate="always",
        ) as batch_op:
            for name, _ in reversed(CONSTRAINTS):
                batch_op.drop_constraint(
                    name,
                    type_="check",
                )
    else:
        for name, _ in reversed(CONSTRAINTS):
            op.drop_constraint(
                name,
                "datasets",
                type_="check",
            )
