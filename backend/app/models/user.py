import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.service import MonitoredService


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("failure_threshold BETWEEN 1 AND 10", name="failure_threshold_range"),
    )

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Incremented on password change/reset: invalidates every previously issued JWT.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    failure_threshold: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    default_interval_seconds: Mapped[int] = mapped_column(
        Integer, default=300, server_default="300"
    )
    default_timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    notify_on_recovery: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    status_page_slug: Mapped[str | None] = mapped_column(String(60), unique=True, index=True)
    status_page_title: Mapped[str | None] = mapped_column(String(120))

    services: Mapped[list["MonitoredService"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )


class PasswordResetToken(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
