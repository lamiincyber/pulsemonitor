import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.models import Incident, IncidentStatus, MonitoredService
from app.repositories.base import Repository


class IncidentRepository(Repository):
    def get_open_for_service(self, service_id: uuid.UUID) -> Incident | None:
        return self.db.scalar(
            select(Incident).where(
                Incident.service_id == service_id, Incident.resolved_at.is_(None)
            )
        )

    def get_owned(self, incident_id: uuid.UUID, owner_id: uuid.UUID) -> Incident | None:
        return self.db.scalar(
            select(Incident)
            .join(Incident.service)
            .options(joinedload(Incident.service))
            .where(Incident.id == incident_id, MonitoredService.owner_id == owner_id)
        )

    def list_owned(
        self,
        owner_id: uuid.UUID,
        *,
        service_id: uuid.UUID | None = None,
        status: IncidentStatus | None = None,
        only_open: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[Incident], int]:
        stmt = (
            select(Incident)
            .join(Incident.service)
            .options(joinedload(Incident.service))
            .where(MonitoredService.owner_id == owner_id)
        )
        if service_id:
            stmt = stmt.where(Incident.service_id == service_id)
        if status:
            stmt = stmt.where(Incident.status == status)
        if only_open:
            stmt = stmt.where(Incident.resolved_at.is_(None))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(Incident.started_at.desc()).offset(offset).limit(limit)
        ).all()
        return rows, total

    def count_open(self, owner_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(Incident)
            .join(Incident.service)
            .where(MonitoredService.owner_id == owner_id, Incident.resolved_at.is_(None))
        )
        return self.db.scalar(stmt) or 0

    def count_for_service_since(self, service_id: uuid.UUID, since: datetime) -> int:
        stmt = select(func.count()).where(
            Incident.service_id == service_id, Incident.started_at >= since
        )
        return self.db.scalar(stmt) or 0

    def list_public(self, service_ids: Sequence[uuid.UUID], since: datetime) -> Sequence[Incident]:
        if not service_ids:
            return []
        return self.db.scalars(
            select(Incident)
            .options(joinedload(Incident.service))
            .where(Incident.service_id.in_(service_ids), Incident.started_at >= since)
            .order_by(Incident.started_at.desc())
            .limit(20)
        ).all()

    def add(self, incident: Incident) -> Incident:
        self.db.add(incident)
        self.db.flush()
        return incident
