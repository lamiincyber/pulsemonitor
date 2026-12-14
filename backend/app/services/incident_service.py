import uuid
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.models import (
    CheckResult,
    Incident,
    IncidentStatus,
    MonitoredService,
    MonitoringCheck,
    NotificationType,
    User,
)
from app.repositories.incident_repository import IncidentRepository
from app.services.notification_service import NotificationService
from app.utils.formatting import format_duration
from app.utils.time import utcnow


class IncidentService:
    """Opens an incident after N consecutive failures and resolves it on recovery.

    Deduplication is guaranteed twice: the service row is locked while a check
    result is applied (one writer at a time) and a partial unique index allows
    only one unresolved incident per service.
    """

    def __init__(self, db: Session, notifications: NotificationService | None = None) -> None:
        self.db = db
        self.incidents = IncidentRepository(db)
        self.notifications = notifications or NotificationService(db)

    def evaluate(self, service: MonitoredService, check: MonitoringCheck, owner: User) -> None:
        open_incident = self.incidents.get_open_for_service(service.id)
        result = CheckResult(check.result)

        if result.counts_as_downtime:
            if open_incident:
                open_incident.failed_checks += 1
                open_incident.cause = check.error_message or open_incident.cause
            elif service.consecutive_failures >= owner.failure_threshold:
                self._open(service, check, owner)
        elif result is CheckResult.SUCCESS and open_incident:
            self._resolve(open_incident, service, owner, check)

    def _open(self, service: MonitoredService, check: MonitoringCheck, owner: User) -> Incident:
        incident = self.incidents.add(
            Incident(
                service_id=service.id,
                status=IncidentStatus.INVESTIGATING,
                title=f"{service.name} está indisponível",
                cause=check.error_message,
                started_at=check.checked_at,
                failed_checks=service.consecutive_failures,
            )
        )
        self.notifications.notify(
            owner,
            NotificationType.SERVICE_DOWN,
            title=f"{service.name} está fora do ar",
            message=check.error_message or "O serviço deixou de responder corretamente.",
            service=service,
            incident=incident,
        )
        return incident

    def _resolve(
        self, incident: Incident, service: MonitoredService, owner: User, check: MonitoringCheck
    ) -> None:
        incident.resolved_at = check.checked_at
        incident.status = IncidentStatus.RESOLVED
        if owner.notify_on_recovery:
            self.notifications.notify(
                owner,
                NotificationType.SERVICE_RECOVERED,
                title=f"{service.name} voltou a operar",
                message=f"Serviço recuperado após {format_duration(incident.duration_seconds)}.",
                service=service,
                incident=incident,
            )

    def resolve_open_for_service(self, service_id: uuid.UUID) -> None:
        incident = self.incidents.get_open_for_service(service_id)
        if incident:
            incident.resolved_at = utcnow()
            incident.status = IncidentStatus.RESOLVED

    def list_incidents(
        self,
        owner: User,
        *,
        service_id: uuid.UUID | None,
        status: IncidentStatus | None,
        only_open: bool,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[Incident], int]:
        return self.incidents.list_owned(
            owner.id,
            service_id=service_id,
            status=status,
            only_open=only_open,
            offset=offset,
            limit=limit,
        )

    def get(self, owner: User, incident_id: uuid.UUID) -> Incident:
        incident = self.incidents.get_owned(incident_id, owner.id)
        if incident is None:
            raise NotFoundError("Incidente não encontrado.")
        return incident

    def update_status(
        self, owner: User, incident_id: uuid.UUID, status: IncidentStatus
    ) -> Incident:
        incident = self.get(owner, incident_id)
        if not incident.is_open:
            raise DomainValidationError("Este incidente já foi resolvido.")
        incident.status = status
        if status is IncidentStatus.RESOLVED:
            incident.resolved_at = utcnow()
        self.db.commit()
        return incident
