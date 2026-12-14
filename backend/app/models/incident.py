import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.types import string_enum
from app.models.enums import IncidentStatus

if TYPE_CHECKING:
    from app.models.service import MonitoredService


class Incident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "incidents"
    __table_args__ = (
        # Database-level guarantee: at most ONE open incident per service.
        Index(
            "uq_incidents_one_open_per_service",
            "service_id",
            unique=True,
            postgresql_where=text("resolved_at IS NULL"),
            sqlite_where=text("resolved_at IS NULL"),
        ),
        Index("ix_incidents_started_at", "started_at"),
    )

    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("monitored_services.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[IncidentStatus] = mapped_column(
        string_enum(IncidentStatus), default=IncidentStatus.INVESTIGATING
    )
    title: Mapped[str] = mapped_column(String(200))
    cause: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_checks: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    service: Mapped["MonitoredService"] = relationship(back_populates="incidents")

    @property
    def is_open(self) -> bool:
        return self.resolved_at is None

    @property
    def duration_seconds(self) -> int:
        end = self.resolved_at or datetime.now(UTC)
        return max(0, int((end - self.started_at).total_seconds()))
