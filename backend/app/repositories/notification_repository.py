import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select, update

from app.models import Notification
from app.repositories.base import Repository


class NotificationRepository(Repository):
    def add(self, notification: Notification) -> Notification:
        self.db.add(notification)
        return notification

    def list_for_user(
        self, user_id: uuid.UUID, *, unread_only: bool, offset: int, limit: int
    ) -> tuple[Sequence[Notification], int]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(Notification.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return rows, total

    def get_owned(self, notification_id: uuid.UUID, user_id: uuid.UUID) -> Notification | None:
        return self.db.scalar(
            select(Notification).where(
                Notification.id == notification_id, Notification.user_id == user_id
            )
        )

    def count_unread(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count()).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
        return self.db.scalar(stmt) or 0

    def mark_all_read(self, user_id: uuid.UUID, now: datetime) -> int:
        result = self.db.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=now)
        )
        return result.rowcount or 0
