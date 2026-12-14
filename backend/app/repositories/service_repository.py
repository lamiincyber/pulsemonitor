import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, or_, select

from app.models import MonitoredService, ServiceStatus
from app.repositories.base import Repository


class ServiceRepository(Repository):
    def get_owned(self, service_id: uuid.UUID, owner_id: uuid.UUID) -> MonitoredService | None:
        """Ownership is part of the WHERE clause: other users' rows are simply invisible."""
        return self.db.scalar(
            select(MonitoredService).where(
                MonitoredService.id == service_id, MonitoredService.owner_id == owner_id
            )
        )

    def get(self, service_id: uuid.UUID) -> MonitoredService | None:
        return self.db.get(MonitoredService, service_id)

    def list_owned(
        self,
        owner_id: uuid.UUID,
        *,
        search: str | None = None,
        status: ServiceStatus | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[MonitoredService], int]:
        stmt = select(MonitoredService).where(MonitoredService.owner_id == owner_id)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(MonitoredService.name.ilike(pattern), MonitoredService.url.ilike(pattern))
            )
        if status:
            stmt = stmt.where(MonitoredService.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(MonitoredService.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return rows, total

    def list_all_owned(self, owner_id: uuid.UUID) -> Sequence[MonitoredService]:
        return self.db.scalars(
            select(MonitoredService)
            .where(MonitoredService.owner_id == owner_id)
            .order_by(MonitoredService.name)
        ).all()

    def list_public(self, owner_id: uuid.UUID) -> Sequence[MonitoredService]:
        return self.db.scalars(
            select(MonitoredService)
            .where(
                MonitoredService.owner_id == owner_id,
                MonitoredService.is_public.is_(True),
                MonitoredService.is_demo.is_(False),  # never publish demonstration data
            )
            .order_by(MonitoredService.name)
        ).all()

    def count_owned(self, owner_id: uuid.UUID) -> int:
        stmt = select(func.count()).where(MonitoredService.owner_id == owner_id)
        return self.db.scalar(stmt) or 0

    def name_exists(
        self, owner_id: uuid.UUID, name: str, exclude_id: uuid.UUID | None = None
    ) -> bool:
        stmt = select(MonitoredService.id).where(
            MonitoredService.owner_id == owner_id, func.lower(MonitoredService.name) == name.lower()
        )
        if exclude_id:
            stmt = stmt.where(MonitoredService.id != exclude_id)
        return self.db.scalar(stmt) is not None

    def add(self, service: MonitoredService) -> MonitoredService:
        self.db.add(service)
        self.db.flush()
        return service

    def delete(self, service: MonitoredService) -> None:
        self.db.delete(service)

    def claim_due(self, now: datetime, limit: int) -> Sequence[MonitoredService]:
        """Lock due services so concurrent schedulers never pick the same row.

        ``FOR UPDATE SKIP LOCKED`` makes a second scheduler instance skip rows
        already locked by the first instead of waiting or double-dispatching.
        """
        return self.db.scalars(
            select(MonitoredService)
            .where(
                MonitoredService.is_active.is_(True),
                MonitoredService.is_demo.is_(False),  # demo URLs are fictitious: never probed
                or_(
                    MonitoredService.next_check_at.is_(None), MonitoredService.next_check_at <= now
                ),
            )
            .order_by(MonitoredService.next_check_at.asc().nulls_first())
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()

    def lock(self, service_id: uuid.UUID) -> MonitoredService | None:
        return self.db.scalar(
            select(MonitoredService).where(MonitoredService.id == service_id).with_for_update()
        )
