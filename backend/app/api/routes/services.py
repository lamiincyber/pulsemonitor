import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser, DbSession, Pagination
from app.api.responses import error_responses
from app.core.config import get_settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limit import RateLimiter, get_rate_limiter
from app.models import CheckResult, ServiceStatus
from app.repositories.check_repository import CheckRepository
from app.schemas.common import Page
from app.schemas.monitoring import CheckRead, Period, ServiceMetrics
from app.schemas.service import ServiceCreate, ServicePatch, ServiceRead, ServiceUpdate
from app.services.metrics_service import MetricsService
from app.services.monitoring_service import MonitoringService
from app.services.service_manager import ServiceManager
from app.utils.time import utcnow

router = APIRouter(prefix="/services", tags=["Services"])


def get_service_manager(db: DbSession) -> ServiceManager:
    return ServiceManager(db)


def get_monitoring_service(db: DbSession) -> MonitoringService:
    return MonitoringService(db)


Manager = Annotated[ServiceManager, Depends(get_service_manager)]


@router.get("", response_model=Page[ServiceRead])
def list_services(
    user: CurrentUser,
    manager: Manager,
    paging: Pagination,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status_filter: Annotated[ServiceStatus | None, Query(alias="status")] = None,
) -> Page[ServiceRead]:
    items, total = manager.list_services(
        user, search=search, status=status_filter, offset=paging.offset, limit=paging.page_size
    )
    return Page(items=items, total=total, page=paging.page, page_size=paging.page_size)


@router.post(
    "",
    response_model=ServiceRead,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409),
)
def create_service(data: ServiceCreate, user: CurrentUser, manager: Manager) -> ServiceRead:
    return manager.with_uptime([manager.create(user, data)])[0]


@router.get("/{service_id}", response_model=ServiceRead, responses=error_responses(404))
def get_service(service_id: uuid.UUID, user: CurrentUser, manager: Manager) -> ServiceRead:
    return manager.with_uptime([manager.get(user, service_id)])[0]


@router.put(
    "/{service_id}",
    response_model=ServiceRead,
    summary="Replace a service (every field is required; use PATCH for partial changes)",
    responses=error_responses(404, 409),
)
def update_service(
    service_id: uuid.UUID, data: ServiceUpdate, user: CurrentUser, manager: Manager
) -> ServiceRead:
    return manager.with_uptime([manager.update(user, service_id, data)])[0]


@router.patch(
    "/{service_id}",
    response_model=ServiceRead,
    summary="Change only the fields sent; the others keep their current values",
    responses=error_responses(404, 409),
)
def patch_service(
    service_id: uuid.UUID, data: ServicePatch, user: CurrentUser, manager: Manager
) -> ServiceRead:
    return manager.with_uptime([manager.patch(user, service_id, data)])[0]


@router.delete(
    "/{service_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(404)
)
def delete_service(service_id: uuid.UUID, user: CurrentUser, manager: Manager) -> Response:
    manager.delete(user, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{service_id}/pause", response_model=ServiceRead, responses=error_responses(404, 409))
def pause_service(service_id: uuid.UUID, user: CurrentUser, manager: Manager) -> ServiceRead:
    return manager.with_uptime([manager.pause(user, service_id)])[0]


@router.post(
    "/{service_id}/resume", response_model=ServiceRead, responses=error_responses(404, 409)
)
def resume_service(service_id: uuid.UUID, user: CurrentUser, manager: Manager) -> ServiceRead:
    return manager.with_uptime([manager.resume(user, service_id)])[0]


@router.post(
    "/{service_id}/check",
    response_model=CheckRead,
    status_code=status.HTTP_201_CREATED,
    summary="Run a check right now (synchronously) and return its result",
    responses=error_responses(404, 409, 429),
)
def run_manual_check(
    service_id: uuid.UUID,
    user: CurrentUser,
    manager: Manager,
    monitoring: Annotated[MonitoringService, Depends(get_monitoring_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> CheckRead:
    service = manager.get_editable(user, service_id)
    settings = get_settings()
    if settings.rate_limit_enabled and not limiter.hit(
        f"manual-check:{user.id}", settings.manual_check_rate_limit_per_minute
    ):
        raise RateLimitedError("Limite de verificações manuais atingido. Aguarde um minuto.")
    check = monitoring.run_check(service.id, manual=True)
    assert check is not None
    return CheckRead.model_validate(check)


@router.get("/{service_id}/checks", response_model=Page[CheckRead], responses=error_responses(404))
def list_checks(
    service_id: uuid.UUID,
    user: CurrentUser,
    manager: Manager,
    db: DbSession,
    paging: Pagination,
    period: Period | None = None,
    result: CheckResult | None = None,
) -> Page[CheckRead]:
    service = manager.get(user, service_id)
    since = utcnow() - timedelta(seconds=period.seconds) if period else None
    rows, total = CheckRepository(db).list_for_service(
        service.id, since=since, result=result, offset=paging.offset, limit=paging.page_size
    )
    return Page(
        items=[CheckRead.model_validate(r) for r in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/{service_id}/metrics", response_model=ServiceMetrics, responses=error_responses(404))
def service_metrics(
    service_id: uuid.UUID,
    user: CurrentUser,
    manager: Manager,
    db: DbSession,
    period: Period = Period.DAY,
) -> ServiceMetrics:
    service = manager.get(user, service_id)
    return MetricsService(db).service_metrics(service, period)
