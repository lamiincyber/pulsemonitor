from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.models.enums import IncidentStatus, ServiceStatus

OverallStatus = Literal["operational", "degraded", "outage", "unknown"]


class DailyUptime(BaseModel):
    day: date
    availability: float | None


class PublicService(BaseModel):
    """Public projection: no URL, owner, or internal identifiers are exposed."""

    name: str
    description: str | None
    status: ServiceStatus
    uptime_30d: float | None
    last_checked_at: datetime | None
    history: list[DailyUptime]


class PublicIncident(BaseModel):
    service_name: str
    title: str
    status: IncidentStatus
    started_at: datetime
    resolved_at: datetime | None


class PublicStatusPage(BaseModel):
    title: str
    overall_status: OverallStatus
    generated_at: datetime
    services: list[PublicService]
    active_incidents: list[PublicIncident]
    recent_incidents: list[PublicIncident]
