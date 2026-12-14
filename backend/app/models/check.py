import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import string_enum
from app.models.enums import CheckResult

if TYPE_CHECKING:
    from app.models.service import MonitoredService


class MonitoringCheck(Base):
    """One HTTP probe. High-volume table: integer PK and a composite index for time ranges."""

    __tablename__ = "monitoring_checks"
    __table_args__ = (Index("ix_monitoring_checks_service_checked_at", "service_id", "checked_at"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("monitored_services.id", ondelete="CASCADE")
    )
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    result: Mapped[CheckResult] = mapped_column(string_enum(CheckResult))
    status_code: Mapped[int | None] = mapped_column(Integer)
    response_time_ms: Mapped[int | None] = mapped_column(Integer)
    error_message: Mapped[str | None] = mapped_column(String(500))
    is_manual: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    service: Mapped["MonitoredService"] = relationship(back_populates="checks")
