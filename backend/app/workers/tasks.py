import logging
import uuid

from sqlalchemy.exc import OperationalError

from app.database.session import SessionLocal
from app.repositories.service_repository import ServiceRepository
from app.services.monitoring_service import MonitoringService
from app.services.scheduler_service import SchedulerService
from app.workers.celery_app import celery_app
from app.workers.locks import single_flight

logger = logging.getLogger("pulsemonitor.tasks")


@celery_app.task(name="app.workers.tasks.dispatch_due_checks")
def dispatch_due_checks() -> int:
    """Reserve due services and enqueue one ``run_service_check`` per service."""
    with SessionLocal() as db:
        service_ids = SchedulerService(db).claim_due_services()
    for service_id in service_ids:
        run_service_check.delay(str(service_id))
    if service_ids:
        logger.info("Dispatched %d checks", len(service_ids))
    return len(service_ids)


@celery_app.task(
    name="app.workers.tasks.run_service_check",
    autoretry_for=(OperationalError,),  # database hiccups: retry, don't lose the check
    retry_backoff=True,
    retry_backoff_max=60,
    max_retries=3,
    soft_time_limit=60,
    time_limit=90,
)
def run_service_check(service_id: str) -> str | None:
    sid = uuid.UUID(service_id)
    with SessionLocal() as db:
        service = ServiceRepository(db).get(sid)
        if service is None or not service.is_active:
            return None
        ttl = service.timeout_seconds + 30
        # Second line of defence against duplicates (e.g. a redelivered message).
        with single_flight(f"check:{service_id}", ttl) as acquired:
            if not acquired:
                logger.info("Check for %s already running, skipping", service_id)
                return None
            check = MonitoringService(db).run_check(sid)
            return check.result.value if check else None


@celery_app.task(name="app.workers.tasks.purge_old_checks")
def purge_old_checks() -> int:
    with SessionLocal() as db:
        deleted = SchedulerService(db).purge_old_checks()
    logger.info("Purged %d old checks", deleted)
    return deleted
