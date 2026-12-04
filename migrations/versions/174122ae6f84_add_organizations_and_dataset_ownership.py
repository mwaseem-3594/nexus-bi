
"""Add organizations and dataset ownership."""

from alembic import op
import sqlalchemy as sa


revision = "174122ae6f84"
down_revision = "a6b7c8d9e0f1"
branch_labels = None
depends_on = None


DEFAULT_ORGANIZATION_ID = "00000000-0000-4000-8000-000000000001"
DEFAULT_ORGANIZATION_NAME = "Nexus BI Development"

FK_NAME = "fk_datasets_organization_id_organizations"


def upgrade() -> None:
    # 1. Create organizations table.
    op.create_table(
        "organizations",
        sa.Column(
            "organization_id",
            sa.String(length=36),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_organizations_name"),
    )

    connection = op.get_bind()

    # 2. Create the default development organization.
    connection.execute(
        sa.text(
            """
            INSERT INTO organizations
                (organization_id, name, created_at)
            VALUES
                (:organization_id, :name, CURRENT_TIMESTAMP)
            """
        ),
        {
            "organization_id": DEFAULT_ORGANIZATION_ID,
            "name": DEFAULT_ORGANIZATION_NAME,
        },
    )

    # 3. Add organization_id as nullable temporarily.
    op.add_column(
        "datasets",
        sa.Column(
            "organization_id",
            sa.String(length=36),
            nullable=True,
        ),
    )

    # 4. Assign existing datasets to the default organization.
    connection.execute(
        sa.text(
            """
            UPDATE datasets
            SET organization_id = :organization_id
            """
        ),
        {"organization_id": DEFAULT_ORGANIZATION_ID},
    )

    # 5. Enforce NOT NULL and create the foreign key.
    if connection.dialect.name == "sqlite":
        # SQLite requires batch table rebuilding for these changes.
        with op.batch_alter_table(
            "datasets",
            recreate="always",
        ) as batch_op:
            batch_op.alter_column(
                "organization_id",
                existing_type=sa.String(length=36),
                nullable=False,
            )

            batch_op.create_foreign_key(
                FK_NAME,
                "organizations",
                ["organization_id"],
                ["organization_id"],
            )
    else:
        # PostgreSQL supports direct ALTER operations.
        op.alter_column(
            "datasets",
            "organization_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )

        op.create_foreign_key(
            FK_NAME,
            "datasets",
            "organizations",
            ["organization_id"],
            ["organization_id"],
        )

    # 6. Add organization index.
    op.create_index(
        "ix_datasets_organization_id",
        "datasets",
        ["organization_id"],
        unique=False,
    )


def downgrade() -> None:
    connection = op.get_bind()

    # 1. Remove organization index.
    op.drop_index(
        "ix_datasets_organization_id",
        table_name="datasets",
    )

    # 2. Remove foreign key and organization column.
    if connection.dialect.name == "sqlite":
        with op.batch_alter_table(
            "datasets",
            recreate="always",
        ) as batch_op:
            batch_op.drop_constraint(
                FK_NAME,
                type_="foreignkey",
            )
            batch_op.drop_column("organization_id")
    else:
        op.drop_constraint(
            FK_NAME,
            "datasets",
            type_="foreignkey",
        )
        op.drop_column(
            "datasets",
            "organization_id",
        )

    # 3. Remove organizations table.
    op.drop_table("organizations")
