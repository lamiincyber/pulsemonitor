import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from app.models.enums import CheckResult
from app.schemas.common import ORMModel


class Period(StrEnum):
    HOUR = "1h"
    DAY = "24h"
    WEEK = "7d"
    MONTH = "30d"

    @property
    def seconds(self) -> int:
        return {"1h": 3_600, "24h": 86_400, "7d": 604_800, "30d": 2_592_000}[self.value]

    @property
    def bucket_seconds(self) -> int:
        """Granularity of chart series for this period."""
        return {"1h": 300, "24h": 3_600, "7d": 21_600, "30d": 86_400}[self.value]


class CheckRead(ORMModel):
    id: int
    service_id: uuid.UUID
    checked_at: datetime
    result: CheckResult
    status_code: int | None
    response_time_ms: int | None
    error_message: str | None
    is_manual: bool


class SeriesPoint(BaseModel):
    bucket: datetime
    checks: int
    failures: int
    availability: float | None
    avg_response_ms: float | None


class ServiceMetrics(BaseModel):
    service_id: uuid.UUID
    period: Period
    availability: float | None
    avg_response_ms: float | None
    min_response_ms: int | None
    max_response_ms: int | None
    p95_response_ms: float | None
    total_checks: int
    successful_checks: int
    failed_checks: int
    excluded_checks: int  # internal monitor errors / blocked: not counted against the target
    incidents: int
    series: list[SeriesPoint]


class ServiceComparison(BaseModel):
    service_id: uuid.UUID
    name: str
    is_demo: bool
    availability: float | None
    avg_response_ms: float | None
    checks: int


class DashboardSummary(BaseModel):
    period: Period
    total_services: int
    online: int
    offline: int
    degraded: int
    paused: int
    pending: int
    avg_availability: float | None
    avg_response_ms: float | None
    active_incidents: int
    unread_notifications: int
    series: list[SeriesPoint]
    comparison: list[ServiceComparison]
