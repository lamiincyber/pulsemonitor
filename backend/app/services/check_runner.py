"""Run due checks inside a single request — the scheduler for hosts without Celery.

Serverless platforms (e.g. Vercel) cannot keep a Celery worker and Beat running. There, a
scheduled HTTP call (``POST /api/internal/run-due-checks``) runs this instead. It reuses the same
pieces as the Celery tasks, so behaviour is identical apart from the cadence:

* ``SchedulerService.claim_due_services`` — ``FOR UPDATE SKIP LOCKED`` claim, so overlapping
  calls never check a service twice;
* ``single_flight`` Redis lock per service;
* ``MonitoringService.run_check`` — probe, record, status, incidents, notifications.
"""

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from app.database.session import SessionLocal
from app.repositories.service_repository import ServiceRepository
from app.services.monitoring_service import MonitoringService
from app.services.scheduler_service import SchedulerService
from app.workers.locks import single_flight

logger = logging.getLogger("pulsemonitor.check_runner")


@dataclass
class RunSummary:
    claimed: int = 0
    checked: int = 0
    skipped: int = 0
    failed: int = 0
    purged: int = 0
    results: dict[str, int] = field(default_factory=dict)
    seconds: float = 0.0


def _check_one(service_id: uuid.UUID) -> str | None:
    with SessionLocal() as db:
        service = ServiceRepository(db).get(service_id)
        if service is None or not service.is_active:
            return None
        with single_flight(f"check:{service_id}", service.timeout_seconds + 30) as acquired:
            if not acquired:
                return None
            check = MonitoringService(db).run_check(service_id)
            return check.result.value if check else None


def run_due_checks(*, max_workers: int = 8, purge: bool = True) -> RunSummary:
    started = time.monotonic()
    summary = RunSummary()
    with SessionLocal() as db:
        service_ids = SchedulerService(db).claim_due_services()
    summary.claimed = len(service_ids)

    if service_ids:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_check_one, sid): sid for sid in service_ids}
            for future, service_id in futures.items():
                try:
                    result = future.result()
                except Exception:
                    # One broken check must not stop the others (the worker behaves the same).
                    logger.exception("Check for service %s failed", service_id)
                    summary.failed += 1
                    continue
                if result is None:
                    summary.skipped += 1
                else:
                    summary.checked += 1
                    summary.results[result] = summary.results.get(result, 0) + 1

    if purge:
        with SessionLocal() as db:
            summary.purged = SchedulerService(db).purge_old_checks()
    summary.seconds = round(time.monotonic() - started, 2)
    logger.info("Ran due checks: %s", summary)
    return summary
