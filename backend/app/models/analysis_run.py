
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class AnalysisRun(Base):
    """Stores the history and results of a Nexus BI analysis."""

    __tablename__ = "analysis_runs"

    __table_args__ = (
        CheckConstraint(
            "status IN ('success', 'failed')",
            name="ck_analysis_runs_status",
        ),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_analysis_runs_file_size",
        ),
        Index(
            "ix_analysis_runs_org_created",
            "organization_id",
            "created_at",
            "analysis_id",
        ),
    )

    analysis_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.organization_id", ondelete="CASCADE"),
        nullable=False,
    )

    # Nullable because temporary uploads do not have stored dataset IDs.
    # SET NULL preserves analysis history if a stored dataset is deleted.
    dataset_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("datasets.dataset_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    source_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    file_size_bytes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Complete analysis output, including partial results for failed runs.
    result: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
