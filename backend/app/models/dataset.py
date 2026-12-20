from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


class Dataset(Base):
    """Database model for uploaded datasets."""

    __tablename__ = "datasets"
    __table_args__ = (
        CheckConstraint(
        "file_size_bytes >= 0",
        name="ck_datasets_file_size_nonnegative",
      ),
      CheckConstraint(
        "row_count IS NULL OR row_count >= 0",
        name="ck_datasets_row_count_nonnegative",
      ),
      CheckConstraint(
        "column_count IS NULL OR column_count >= 0",
        name="ck_datasets_column_count_nonnegative",
     ),
      CheckConstraint(
        "file_type IN ('csv', 'xlsx')",
        name="ck_datasets_file_type",
      ),
      Index(
       "ix_datasets_org_uploaded_dataset",
       "organization_id",
       "uploaded_at",
        "dataset_id",
      ),
    )

    dataset_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.organization_id"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    stored_filename: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="datasets"
    )
