import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import MonitoredService, ServiceStatus, User
from app.repositories.check_repository import BucketAggregate, CheckRepository
from app.repositories.incident_repository import IncidentRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.service_repository import ServiceRepository
from app.schemas.monitoring import (
    DashboardSummary,
    Period,
    SeriesPoint,
    ServiceComparison,
    ServiceMetrics,
)
from app.utils.time import utcnow


class MetricsService:
    """Availability = successful checks / checks that measured the target.

    Checks with result ``internal_error`` or ``blocked`` say nothing about the
    target's health, so they are excluded from the denominator instead of being
    counted as downtime.
    """

    def __init__(self, db: Session) -> None:
        self.checks = CheckRepository(db)
        self.services = ServiceRepository(db)
        self.incidents = IncidentRepository(db)
        self.notifications = NotificationRepository(db)

    def service_metrics(self, service: MonitoredService, period: Period) -> ServiceMetrics:
        since = utcnow() - timedelta(seconds=period.seconds)
        aggregate = self.checks.aggregate([service.id], since)
        series = self.checks.time_series([service.id], since, period.bucket_seconds)
        return ServiceMetrics(
            service_id=service.id,
            period=period,
            availability=aggregate.availability,
            avg_response_ms=aggregate.avg_response_ms,
            min_response_ms=aggregate.min_response_ms,
            max_response_ms=aggregate.max_response_ms,
            p95_response_ms=aggregate.p95_response_ms,
            total_checks=aggregate.total,
            successful_checks=aggregate.successes,
            failed_checks=aggregate.failures,
            excluded_checks=aggregate.excluded,
            incidents=self.incidents.count_for_service_since(service.id, since),
            series=_to_points(series),
        )

    def dashboard(self, owner: User, period: Period) -> DashboardSummary:
        since = utcnow() - timedelta(seconds=period.seconds)
        services = self.services.list_all_owned(owner.id)
        ids = [s.id for s in services]
        per_service = self.checks.aggregate_per_service(ids, since)
        overall = self.checks.aggregate(ids, since) if ids else None

        comparison = [
            ServiceComparison(
                service_id=s.id,
                name=s.name,
                is_demo=s.is_demo,
                availability=per_service[s.id].availability if s.id in per_service else None,
                avg_response_ms=per_service[s.id].avg_response_ms if s.id in per_service else None,
                checks=per_service[s.id].total if s.id in per_service else 0,
            )
            for s in services
        ]
        availabilities = [c.availability for c in comparison if c.availability is not None]
        counts = {status: 0 for status in ServiceStatus}
        for service in services:
            counts[service.status] += 1

        return DashboardSummary(
            period=period,
            total_services=len(services),
            online=counts[ServiceStatus.UP],
            offline=counts[ServiceStatus.DOWN],
            degraded=counts[ServiceStatus.DEGRADED],
            paused=counts[ServiceStatus.PAUSED],
            pending=counts[ServiceStatus.PENDING],
            avg_availability=(
                round(sum(availabilities) / len(availabilities), 3) if availabilities else None
            ),
            avg_response_ms=overall.avg_response_ms if overall else None,
            active_incidents=self.incidents.count_open(owner.id),
            unread_notifications=self.notifications.count_unread(owner.id),
            series=_to_points(self.checks.time_series(ids, since, period.bucket_seconds)),
            comparison=comparison,
        )

    def daily_availability(
        self, service_ids: list[uuid.UUID], days: int
    ) -> dict[uuid.UUID, dict[datetime, float | None]]:
        """Availability per UTC day for several services, computed in one query."""
        since = _start_of_day(utcnow()) - timedelta(days=days - 1)
        per_service = self.checks.time_series_per_service(service_ids, since, 86_400)
        return {
            service_id: {point.bucket: _availability(point) for point in series}
            for service_id, series in per_service.items()
        }


def _availability(point: BucketAggregate) -> float | None:
    measured = point.successes + point.failures
    return round(point.successes * 100 / measured, 2) if measured else None


def _to_points(series: list[BucketAggregate]) -> list[SeriesPoint]:
    return [
        SeriesPoint(
            bucket=point.bucket,
            checks=point.checks,
            failures=point.failures,
            availability=_availability(point),
            avg_response_ms=point.avg_response_ms,
        )
        for point in series
    ]


def _start_of_day(moment: datetime) -> datetime:
    return moment.replace(hour=0, minute=0, second=0, microsecond=0)
