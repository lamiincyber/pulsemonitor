"""Notification fan-out.

Each delivery mechanism is a ``NotificationChannel``. In-app notifications are
the only channel enabled today; e-mail/webhook channels can be added by
implementing the protocol and registering them, without touching the
monitoring or incident logic that emits events.
"""

from typing import Protocol

from sqlalchemy.orm import Session

from app.models import Incident, MonitoredService, Notification, NotificationType, User
from app.repositories.notification_repository import NotificationRepository


class NotificationChannel(Protocol):
    def deliver(self, user: User, notification: Notification) -> None: ...


class InAppChannel:
    def __init__(self, db: Session) -> None:
        self.repository = NotificationRepository(db)

    def deliver(self, user: User, notification: Notification) -> None:
        self.repository.add(notification)


class NotificationService:
    def __init__(self, db: Session, channels: list[NotificationChannel] | None = None) -> None:
        self.channels = channels if channels is not None else [InAppChannel(db)]

    def notify(
        self,
        user: User,
        type_: NotificationType,
        title: str,
        message: str,
        service: MonitoredService | None = None,
        incident: Incident | None = None,
    ) -> Notification:
        notification = Notification(
            user_id=user.id,
            type=type_,
            title=title[:200],
            message=message[:500],
            service_id=service.id if service else None,
            incident_id=incident.id if incident else None,
        )
        for channel in self.channels:
            channel.deliver(user, notification)
        return notification
