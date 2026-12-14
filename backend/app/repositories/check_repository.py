import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Float, case, cast, delete, func, select

from app.models import CheckResult, MonitoringCheck
from app.repositories.base import Repository

SUCCESS = CheckResult.SUCCESS.value
DOWNTIME = [r.value for r in CheckResult if r.counts_as_downtime]
MEASURABLE = [SUCCESS, *DOWNTIME]


@dataclass(frozen=True)
class CheckAggregate:
    total: int
    successes: int
    failures: int
    avg_response_ms: float | None
    min_response_ms: int | None
    max_response_ms: int | None
    p95_response_ms: float | None

    @property
    def excluded(self) -> int:
        return self.total - self.successes - self.failures

    @property
    def availability(self) -> float | None:
        measured = self.successes + self.failures
        return round(self.successes * 100 / measured, 3) if measured else None


@dataclass(frozen=True)
class BucketAggregate:
    bucket: datetime
    checks: int
    successes: int
    failures: int
    avg_response_ms: float | None


def _success_count():
    return func.count().filter(MonitoringCheck.result == SUCCESS)


def _failure_count():
    return func.count().filter(MonitoringCheck.result.in_(DOWNTIME))


def _successful_response_time():
    # Latency statistics only consider responses that actually arrived successfully.
    return case((MonitoringCheck.result == SUCCESS, MonitoringCheck.response_time_ms))


class CheckRepository(Repository):
    def add(self, check: MonitoringCheck) -> MonitoringCheck:
        self.db.add(check)
        self.db.flush()
        return check

    def list_for_service(
        self,
        service_id: uuid.UUID,
        *,
        since: datetime | None = None,
        result: CheckResult | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[MonitoringCheck], int]:
        stmt = select(MonitoringCheck).where(MonitoringCheck.service_id == service_id)
        if since:
            stmt = stmt.where(MonitoringCheck.checked_at >= since)
        if result:
            stmt = stmt.where(MonitoringCheck.result == result)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(MonitoringCheck.checked_at.desc(), MonitoringCheck.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return rows, total

    def recent_results(self, service_id: uuid.UUID, limit: int) -> list[CheckResult]:
        rows = self.db.scalars(
            select(MonitoringCheck.result)
            .where(MonitoringCheck.service_id == service_id)
            .order_by(MonitoringCheck.checked_at.desc(), MonitoringCheck.id.desc())
            .limit(limit)
        ).all()
        return list(rows)

    def aggregate(self, service_ids: Sequence[uuid.UUID], since: datetime) -> CheckAggregate:
        response = _successful_response_time()
        row = self.db.execute(
            select(
                func.count(),
                _success_count(),
                _failure_count(),
                func.avg(response),
                func.min(response),
                func.max(response),
                func.percentile_cont(0.95).within_group(cast(response, Float)),
            ).where(
                MonitoringCheck.service_id.in_(service_ids), MonitoringCheck.checked_at >= since
            )
        ).one()
        return CheckAggregate(
            total=row[0],
            successes=row[1],
            failures=row[2],
            avg_response_ms=_round(row[3]),
            min_response_ms=row[4],
            max_response_ms=row[5],
            p95_response_ms=_round(row[6]),
        )

    def aggregate_per_service(
        self, service_ids: Sequence[uuid.UUID], since: datetime
    ) -> dict[uuid.UUID, CheckAggregate]:
        if not service_ids:
            return {}
        response = _successful_response_time()
        rows = self.db.execute(
            select(
                MonitoringCheck.service_id,
                func.count(),
                _success_count(),
                _failure_count(),
                func.avg(response),
            )
            .where(MonitoringCheck.service_id.in_(service_ids), MonitoringCheck.checked_at >= since)
            .group_by(MonitoringCheck.service_id)
        ).all()
        return {
            row[0]: CheckAggregate(row[1], row[2], row[3], _round(row[4]), None, None, None)
            for row in rows
        }

    def time_series(
        self, service_ids: Sequence[uuid.UUID], since: datetime, bucket_seconds: int
    ) -> list[BucketAggregate]:
        """Group checks in fixed-width time buckets (epoch floor) computed by PostgreSQL."""
        if not service_ids:
            return []
        epoch = func.extract("epoch", MonitoringCheck.checked_at)
        bucket = func.to_timestamp(func.floor(epoch / bucket_seconds) * bucket_seconds).label(
            "bucket"
        )
        rows = self.db.execute(
            select(
                bucket,
                func.count(),
                _success_count(),
                _failure_count(),
                func.avg(_successful_response_time()),
            )
            .where(MonitoringCheck.service_id.in_(service_ids), MonitoringCheck.checked_at >= since)
            .group_by(bucket)
            .order_by(bucket)
        ).all()
        return [BucketAggregate(r[0], r[1], r[2], r[3], _round(r[4])) for r in rows]

    def time_series_per_service(
        self, service_ids: Sequence[uuid.UUID], since: datetime, bucket_seconds: int
    ) -> dict[uuid.UUID, list[BucketAggregate]]:
        """Like ``time_series`` but one series per service, in a single query."""
        if not service_ids:
            return {}
        epoch = func.extract("epoch", MonitoringCheck.checked_at)
        bucket = func.to_timestamp(func.floor(epoch / bucket_seconds) * bucket_seconds).label(
            "bucket"
        )
        rows = self.db.execute(
            select(
                MonitoringCheck.service_id,
                bucket,
                func.count(),
                _success_count(),
                _failure_count(),
                func.avg(_successful_response_time()),
            )
            .where(MonitoringCheck.service_id.in_(service_ids), MonitoringCheck.checked_at >= since)
            .group_by(MonitoringCheck.service_id, bucket)
            .order_by(MonitoringCheck.service_id, bucket)
        ).all()
        series: dict[uuid.UUID, list[BucketAggregate]] = {}
        for r in rows:
            series.setdefault(r[0], []).append(
                BucketAggregate(r[1], r[2], r[3], r[4], _round(r[5]))
            )
        return series

    def delete_older_than(self, cutoff: datetime) -> int:
        result = self.db.execute(delete(MonitoringCheck).where(MonitoringCheck.checked_at < cutoff))
        return result.rowcount or 0


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), 1)
