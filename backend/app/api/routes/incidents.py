import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, Pagination
from app.api.responses import error_responses
from app.models import Incident, IncidentStatus
from app.schemas.common import Page
from app.schemas.incident import IncidentRead, IncidentStatusUpdate
from app.services.incident_service import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def _to_read(incident: Incident) -> IncidentRead:
    return IncidentRead(
        id=incident.id,
        service_id=incident.service_id,
        service_name=incident.service.name,
        status=incident.status,
        title=incident.title,
        cause=incident.cause,
        started_at=incident.started_at,
        resolved_at=incident.resolved_at,
        duration_seconds=incident.duration_seconds,
        failed_checks=incident.failed_checks,
    )


@router.get("", response_model=Page[IncidentRead])
def list_incidents(
    user: CurrentUser,
    db: DbSession,
    paging: Pagination,
    service_id: uuid.UUID | None = None,
    status: IncidentStatus | None = None,
    only_open: bool = False,
) -> Page[IncidentRead]:
    rows, total = IncidentService(db).list_incidents(
        user,
        service_id=service_id,
        status=status,
        only_open=only_open,
        offset=paging.offset,
        limit=paging.page_size,
    )
    return Page(
        items=[_to_read(i) for i in rows], total=total, page=paging.page, page_size=paging.page_size
    )


@router.get("/{incident_id}", response_model=IncidentRead, responses=error_responses(404))
def get_incident(incident_id: uuid.UUID, user: CurrentUser, db: DbSession) -> IncidentRead:
    return _to_read(IncidentService(db).get(user, incident_id))


@router.patch("/{incident_id}", response_model=IncidentRead, responses=error_responses(404))
def update_incident(
    incident_id: uuid.UUID, data: IncidentStatusUpdate, user: CurrentUser, db: DbSession
) -> IncidentRead:
    incident = IncidentService(db).update_status(user, incident_id, IncidentStatus(data.status))
    return _to_read(incident)
