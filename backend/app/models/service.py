import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.types import string_enum
from app.models.enums import HttpMethod, ServiceStatus

if TYPE_CHECKING:
    from app.models.check import MonitoringCheck
    from app.models.incident import Incident
    from app.models.user import User


class MonitoredService(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "monitored_services"
    __table_args__ = (
        # Case-insensitive: "API" and "api" are the same name for one owner. Enforced by the
        # database too, so concurrent requests cannot both pass the application check.
        Index(
            "uq_monitored_services_owner_lower_name", "owner_id", text("lower(name)"), unique=True
        ),
        CheckConstraint("interval_seconds > 0", name="interval_positive"),
        CheckConstraint("timeout_seconds > 0", name="timeout_positive"),
        CheckConstraint("timeout_seconds < interval_seconds", name="timeout_below_interval"),
        CheckConstraint(
            "expected_status_code IS NULL OR expected_status_code BETWEEN 100 AND 599",
            name="expected_status_range",
        ),
        # The scheduler's hot query: "active services whose next check is due".
        Index("ix_monitored_services_due", "is_active", "next_check_at"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(2048))
    description: Mapped[str | None] = mapped_column(String(500))
    http_method: Mapped[HttpMethod] = mapped_column(string_enum(HttpMethod), default=HttpMethod.GET)
    expected_status_code: Mapped[int | None] = mapped_column(Integer)
    interval_seconds: Mapped[int] = mapped_column(Integer)
    timeout_seconds: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Demonstration data created by scripts/demo_data.py. Demo services are never probed by
    # the worker, never shown on the public status page and cannot be edited through the API;
    # `scripts/demo_data.py remove` deletes exactly the rows with this flag (and their data).
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    status: Mapped[ServiceStatus] = mapped_column(
        string_enum(ServiceStatus), default=ServiceStatus.PENDING
    )
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status_code: Mapped[int | None] = mapped_column(Integer)
    last_response_time_ms: Mapped[int | None] = mapped_column(Integer)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped["User"] = relationship(back_populates="services")
    checks: Mapped[list["MonitoringCheck"]] = relationship(
        back_populates="service", cascade="all, delete-orphan", passive_deletes=True
    )
    incidents: Mapped[list["Incident"]] = relationship(
        back_populates="service", cascade="all, delete-orphan", passive_deletes=True
    )
