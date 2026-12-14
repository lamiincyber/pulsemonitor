import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import CheckResult, MonitoredService, MonitoringCheck, ServiceStatus
from app.repositories.check_repository import CheckRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.user_repository import UserRepository
from app.services.http_probe import HttpProber, ProbeOutcome
from app.services.incident_service import IncidentService
from app.utils.time import utcnow

logger = logging.getLogger("pulsemonitor.monitoring")


class MonitoringService:
    """Runs one check end-to-end: probe → persist → update status → evaluate incidents."""

    def __init__(
        self,
        db: Session,
        prober: HttpProber | None = None,
        incidents: IncidentService | None = None,
    ) -> None:
        self.db = db
        self.prober = prober or HttpProber()
        self.services = ServiceRepository(db)
        self.checks = CheckRepository(db)
        self.users = UserRepository(db)
        self.incidents = incidents or IncidentService(db)

    def run_check(self, service_id: uuid.UUID, *, manual: bool = False) -> MonitoringCheck | None:
        service = self.services.get(service_id)
        if service is None or (not manual and not service.is_active):
            return None

        checked_at = utcnow()
        outcome = self._safe_probe(service)
        # The network call happens WITHOUT holding a row lock; the lock is only taken
        # for the short read-modify-write of the counters below.
        self.db.rollback()
        locked = self.services.lock(service_id)
        if locked is None:  # deleted while we were probing
            return None

        check = self.checks.add(
            MonitoringCheck(
                service_id=locked.id,
                checked_at=checked_at,
                result=outcome.result,
                status_code=outcome.status_code,
                response_time_ms=outcome.response_time_ms,
                error_message=outcome.error_message,
                is_manual=manual,
            )
        )
        owner = self.users.get(locked.owner_id)
        assert owner is not None
        self._apply_outcome(locked, outcome, checked_at, owner.failure_threshold)
        # A paused service is outside its observation window: a manual check is recorded
        # (useful to test before resuming) but must not open incidents or notify anyone.
        if locked.is_active:
            self.incidents.evaluate(locked, check, owner)
        self.db.commit()
        return check

    def _safe_probe(self, service: MonitoredService) -> ProbeOutcome:
        try:
            return self.prober.probe(
                service.url,
                service.http_method,
                service.timeout_seconds,
                service.expected_status_code,
            )
        except Exception:
            # A bug or resource problem in the monitor itself must never be reported
            # as downtime of the user's service.
            logger.exception("Monitor failure while checking service %s", service.id)
            return ProbeOutcome(
                CheckResult.INTERNAL_ERROR, error_message="Falha interna do monitor."
            )

    @staticmethod
    def _apply_outcome(
        service: MonitoredService,
        outcome: ProbeOutcome,
        checked_at: datetime,
        failure_threshold: int,
    ) -> None:
        service.last_checked_at = checked_at
        service.last_status_code = outcome.status_code
        service.last_response_time_ms = outcome.response_time_ms
        if not service.is_active:
            return  # paused: keep status and failure counters untouched (see run_check)

        if outcome.result is CheckResult.SUCCESS:
            service.consecutive_failures = 0
            new_status = ServiceStatus.UP
        elif outcome.result.counts_as_downtime:
            service.consecutive_failures += 1
            is_down = service.consecutive_failures >= failure_threshold
            new_status = ServiceStatus.DOWN if is_down else ServiceStatus.DEGRADED
        else:
            return  # blocked / internal error: not evidence about the target's health

        service.status = new_status
        if service.next_check_at is None:
            service.next_check_at = checked_at + timedelta(seconds=service.interval_seconds)
